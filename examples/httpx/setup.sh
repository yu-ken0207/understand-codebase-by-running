#!/usr/bin/env bash
# Set up the httpx example in one go: clone httpx, install it in a virtual environment, copy this tour into
# httpx/learn/, check that every breakpoint is reached, then build launch.json, the README, diagrams and the player.
#
# usage: bash examples/httpx/setup.sh [target folder]      (default: ./httpx)
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TOOL="$(cd "$HERE/../.." && pwd)"
TARGET="${1:-httpx}"
HTTPX_REF="e347fb5"          # the httpx commit this tour was written and checked against
PY="${PYTHON:-python3}"

if [ ! -d "$TARGET/.git" ]; then
  git clone --quiet https://github.com/encode/httpx "$TARGET"
fi
cd "$TARGET"
git checkout --quiet "$HTTPX_REF"

[ -d .venv ] || "$PY" -m venv .venv
.venv/bin/pip install --quiet --upgrade pip
.venv/bin/pip install --quiet -e .

mkdir -p learn
cp "$HERE"/tour.json "$HERE"/*.py learn/

T="$TOOL/scripts/tour.py"
"$PY" "$T" check   learn/tour.json
"$PY" "$T" build   learn/tour.json
"$PY" "$T" diagram learn/tour.json > /dev/null
"$PY" "$T" player  learn/tour.json

cat <<EOF

Ready.
  Step through it: open $(pwd) in VS Code, pick a scenario under Run and Debug, set the breakpoints listed in
                   learn/README.md and start debugging.
  Player:          python3 -m http.server 8000 --directory $(pwd)/learn/diagrams   then open http://127.0.0.1:8000/player.html
EOF
