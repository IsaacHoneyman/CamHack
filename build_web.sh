#!/usr/bin/env bash
# Build the browser version of Pigeon Loss with pygbag (pygame-ce -> WebAssembly).
#
#   ./build_web.sh          build build/web.zip  (upload that to itch.io as an HTML5 game)
#   ./build_web.sh serve    build, then serve it at http://localhost:8000 to try it locally
#
# Only the game's own files are copied into build/stage first, so .venv, saves and
# caches never end up in the web package.
set -euo pipefail
cd "$(dirname "$0")"

PY=.venv/bin/python
"$PY" -c "import pygbag" 2>/dev/null || uv pip install pygbag

rm -rf build/stage
mkdir -p build/stage/game build/stage/assets
cp ./*.py build/stage/
cp game/*.py build/stage/game/
cp -r assets/fonts build/stage/assets/
cp image.png build/stage/  # the easter egg's picture

if [ "${1:-}" = "serve" ]; then
    "$PY" -m pygbag --title "Pigeon Loss" --icon assets/icon/favicon.png --app_name pigeon-loss build/stage
else
    "$PY" -m pygbag --build --archive --title "Pigeon Loss" --icon assets/icon/favicon.png --app_name pigeon-loss build/stage
    cp build/stage/build/web.zip build/web.zip
    echo
    echo "Built build/web.zip - upload it to itch.io (Kind of project: HTML, 'This file will be played in the browser')."
fi
