#!/usr/bin/env bash
# Build the web app into the Python package, then publish a static copy of it
# with the invented demo session to docs/ for GitHub Pages. No real
# transcript is ever read: the data comes from constellation/demo.py.
set -euo pipefail
cd "$(dirname "$0")/.."
(cd web && npm run --silent build)
find docs -mindepth 1 -maxdepth 1 ! -name img -exec rm -rf {} +
cp -R constellation/web/. docs/
touch docs/.nojekyll
python3 - <<'PY'
import json, tempfile
from pathlib import Path
from constellation.demo import write_demo
from constellation.server import Store

root = Path(tempfile.mkdtemp(prefix="constellation-site-"))
write_demo(root)
store = Store(root)
out = Path("docs/data")
out.mkdir(parents=True, exist_ok=True)
sessions = store.sessions()
for s in sessions:
    data = store.session(s["id"], redact=False)
    data["live"] = False
    s["live"] = False
    s["mtime"] = data["session"]["end"]
    data["mtime"] = s["mtime"]
    (out / f"{s['id']}.json").write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
(out / "sessions.json").write_text(json.dumps({"sessions": sessions}, separators=(",", ":")), encoding="utf-8")
print(f"docs/: app + {len(sessions)} demo session(s)")
PY
python3 -m constellation demo --no-open -o docs/viewer.html >/dev/null
