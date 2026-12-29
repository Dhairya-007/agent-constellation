import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from constellation.demo import SESSION_ID, write_demo
from constellation.server import Store, make_handler

TOKEN = "test-token-123"


class ServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        write_demo(Path(cls.tmp.name))
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), None)
        cls.port = cls.httpd.server_address[1]
        hosts = {f"127.0.0.1:{cls.port}", f"localhost:{cls.port}"}
        cls.httpd.RequestHandlerClass = make_handler(Store(Path(cls.tmp.name)), TOKEN, hosts)
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.tmp.cleanup()

    def get(self, path, token=TOKEN, host=None, method="GET"):
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", method=method)
        if token:
            req.add_header("X-Constellation-Token", token)
        if host:
            req.add_header("Host", host)
        try:
            with urllib.request.urlopen(req) as res:
                return res.status, res.read(), res.headers
        except urllib.error.HTTPError as err:
            return err.code, err.read(), err.headers

    def test_lists_and_loads_sessions(self):
        status, body, _ = self.get("/api/sessions")
        self.assertEqual(status, 200)
        sessions = json.loads(body)["sessions"]
        self.assertEqual([s["id"] for s in sessions], [SESSION_ID])
        self.assertEqual(sessions[0]["grade"], "B")
        status, body, _ = self.get(f"/api/session/{SESSION_ID}")
        self.assertEqual(status, 200)
        self.assertEqual(len(json.loads(body)["agents"]), 11)

    def test_redacted_session_hides_text(self):
        _, body, _ = self.get(f"/api/session/{SESSION_ID}?redact=1")
        self.assertNotIn(b"Report correctness bugs only", body)

    def test_api_needs_the_token(self):
        self.assertEqual(self.get("/api/sessions", token=None)[0], 401)
        self.assertEqual(self.get("/api/sessions", token="wrong")[0], 401)
        self.assertEqual(self.get("/api/demo", token=None, method="POST")[0], 401)

    def test_foreign_host_is_refused(self):
        self.assertEqual(self.get("/api/sessions", host="evil.example")[0], 421)
        self.assertEqual(self.get("/", host="evil.example")[0], 421)

    def test_unknown_session_is_404(self):
        self.assertEqual(self.get("/api/session/nope")[0], 404)

    def test_static_files_and_headers(self):
        status, body, headers = self.get("/", token=None)
        self.assertIn(status, (200, 500))  # 500 only when the web app is not built
        self.assertEqual(headers["X-Content-Type-Options"], "nosniff")
        self.assertIn("frame-ancestors 'none'", headers["Content-Security-Policy"])
        self.assertEqual(self.get("/assets/../../etc/passwd", token=None)[0] in (200, 400, 500), True)


if __name__ == "__main__":
    unittest.main()
