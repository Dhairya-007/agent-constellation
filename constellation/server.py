"""`constellation serve`: the app, served from this machine to this machine.

The server binds to 127.0.0.1 only. Every API call must carry a random
token minted at start-up (it is in the URL the CLI opens), and the Host
header must name this server, so neither another site in the browser nor a
DNS-rebinding page can read transcripts through it. Static files carry no
session data and are served without the token.
"""

from __future__ import annotations

import hmac
import json
import mimetypes
import secrets
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from . import __version__
from .parse import find_sessions, load_session
from .render import session_data

LIVE_WINDOW = 120  # seconds since the transcript last changed


class Store:
    """Sessions under one root, parsed lazily and cached by file mtime."""

    def __init__(self, root: Path | None):
        self.root = root
        self.lock = threading.Lock()
        self.cache: dict = {}  # path -> (mtime, session_data)
        self.demo_root: Path | None = None

    def _roots(self) -> list:
        roots = [self.root]
        if self.demo_root:
            roots.append(self.demo_root)
        return roots

    def _paths(self) -> list:
        found = []
        for root in self._roots():
            try:
                found += find_sessions(root)
            except OSError:
                continue
        found.sort(key=lambda item: item[2], reverse=True)
        return found

    def data_for(self, path: Path, mtime: float, redact: bool = False) -> dict:
        key = (str(path), redact)
        with self.lock:
            hit = self.cache.get(key)
            if hit and hit[0] == mtime:
                return hit[1]
        data = session_data(load_session(path), redact=redact)
        data["mtime"] = mtime
        data["live"] = time.time() - mtime < LIVE_WINDOW
        data["demo"] = bool(self.demo_root and self.demo_root in path.parents)
        with self.lock:
            self.cache[key] = (mtime, data)
        return data

    def sessions(self) -> list:
        out = []
        for path, count, mtime in self._paths():
            try:
                data = self.data_for(path, mtime)
            except Exception:  # one unreadable transcript must not hide the rest
                continue
            s, rep = data["session"], data["report"]
            out.append({
                "id": s["id"],
                "project": s["project"],
                "title": s["title"],
                "start": s["start"],
                "end": s["end"],
                "mtime": mtime,
                "agents": count,
                "tokens": s["total_tokens"],
                "grade": rep["grade"],
                "score": rep["score"],
                "peak": rep["peak"],
                "live": time.time() - mtime < LIVE_WINDOW,
                "demo": data["demo"],
            })
        return out

    def session(self, session_id: str, redact: bool) -> dict | None:
        for path, _count, mtime in self._paths():
            if path.stem == session_id:
                return self.data_for(path, mtime, redact)
        return None

    def add_demo(self) -> str:
        from .demo import SESSION_ID, write_demo

        with self.lock:
            if not self.demo_root:
                self.demo_root = Path(tempfile.mkdtemp(prefix="constellation-demo-"))
                write_demo(self.demo_root)
        return SESSION_ID


def web_root():
    return resources.files("constellation").joinpath("web")


def make_handler(store: Store, token: str, allowed_hosts: set):
    class Handler(BaseHTTPRequestHandler):
        server_version = f"agent-constellation/{__version__}"

        def log_message(self, fmt, *args):  # keep the terminal quiet
            return

        def _send(self, status: int, body: bytes, ctype: str, cache: str = "no-store"):
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", cache)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Cross-Origin-Resource-Policy", "same-origin")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
                "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'",
            )
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def _json(self, status: int, payload) -> None:
            body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            self._send(status, body, "application/json; charset=utf-8")

        def _host_ok(self) -> bool:
            return (self.headers.get("Host") or "").lower() in allowed_hosts

        def _token_ok(self) -> bool:
            given = self.headers.get("X-Constellation-Token") or ""
            return hmac.compare_digest(given.encode(), token.encode())

        def do_HEAD(self):
            self.do_GET()

        def do_GET(self):
            if not self._host_ok():
                return self._json(421, {"error": "wrong host"})
            url = urlparse(self.path)
            if url.path.startswith("/api/"):
                if not self._token_ok():
                    return self._json(401, {"error": "missing or wrong token"})
                return self._api(url)
            return self._static(url.path)

        def do_POST(self):
            if not self._host_ok():
                return self._json(421, {"error": "wrong host"})
            if not self._token_ok():
                return self._json(401, {"error": "missing or wrong token"})
            if urlparse(self.path).path == "/api/demo":
                return self._json(200, {"id": store.add_demo()})
            return self._json(404, {"error": "not found"})

        def _api(self, url):
            query = parse_qs(url.query)
            if url.path == "/api/info":
                return self._json(200, {"version": __version__, "root": str(store.root or "~/.claude/projects")})
            if url.path == "/api/sessions":
                return self._json(200, {"sessions": store.sessions()})
            if url.path.startswith("/api/session/"):
                session_id = unquote(url.path[len("/api/session/"):])
                data = store.session(session_id, redact=query.get("redact", ["0"])[0] == "1")
                if data is None:
                    return self._json(404, {"error": "no such session"})
                return self._json(200, data)
            return self._json(404, {"error": "not found"})

        def _static(self, path: str):
            root = web_root()
            rel = path.lstrip("/") or "index.html"
            parts = [p for p in rel.split("/") if p not in ("", ".")]
            if any(p == ".." or "\\" in p for p in parts):
                return self._json(400, {"error": "bad path"})
            node = root
            for part in parts:
                node = node.joinpath(part)
            if not node.is_file():
                node = root.joinpath("index.html")  # single-page app fallback
                if not node.is_file():
                    msg = b"The web app is not built. Run: cd web && npm install && npm run build"
                    return self._send(500, msg, "text/plain; charset=utf-8")
            ctype = mimetypes.guess_type(node.name)[0] or "application/octet-stream"
            if ctype.startswith("text/") or ctype in ("application/javascript", "image/svg+xml"):
                ctype += "; charset=utf-8"
            cache = "public, max-age=31536000, immutable" if "/assets/" in path else "no-store"
            return self._send(200, node.read_bytes(), ctype, cache)

    return Handler


def serve(root: Path | None, port: int = 0, open_browser: bool = True) -> int:
    import webbrowser

    store = Store(root)
    token = secrets.token_urlsafe(24)
    httpd = ThreadingHTTPServer(("127.0.0.1", port), None)
    real_port = httpd.server_address[1]
    allowed = {f"127.0.0.1:{real_port}", f"localhost:{real_port}"}
    httpd.RequestHandlerClass = make_handler(store, token, allowed)
    url = f"http://127.0.0.1:{real_port}/#token={token}"
    print(f"Agent Constellation is running at {url}", flush=True)
    print("Only this machine can reach it. Press Ctrl+C to stop.", flush=True)
    if open_browser:
        threading.Timer(0.3, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        httpd.server_close()
    return 0
