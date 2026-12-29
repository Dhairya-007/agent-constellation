#!/usr/bin/env bash
# Rebuild docs/index.html, the live demo, from the made-up demo session.
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m constellation demo --no-open -o docs/index.html
