#!/bin/bash
# Double-click in Finder (or run ./start-local.command) to start riparia on this
# computer: starts the server, fills a demo room, and opens the browser.
# Close this window or press Ctrl+C to stop.
cd "$(dirname "$0")" || exit 1

fail() { echo; echo "Could not start: $1"; read -r -p "Press Return to close."; exit 1; }

PY=.venv/bin/python
[ -x "$PY" ] || fail "the Python environment is missing. See Install in README.md."
if [ ! -f web/dist/index.html ]; then
  echo "Building the web pages (first time only)..."
  (cd web && npm install && npm run build) || fail "the web build did not finish."
fi

# First free port from 8000 up.
PORT=8000
while lsof -nP -iTCP:"$PORT" -sTCP:LISTEN >/dev/null 2>&1; do PORT=$((PORT + 1)); done
URL="http://localhost:$PORT"

mkdir -p .data
echo "Starting riparia. This can take up to a minute the first time; the browser opens by itself."
RIPARIA_DB=.data/riparia.db RIPARIA_STATIC=web/dist "$PY" -m uvicorn riparia.server.app:app --port "$PORT" --log-level warning &
SERVER=$!
trap 'kill "$SERVER" 2>/dev/null' EXIT
trap 'exit 0' INT TERM HUP

for _ in $(seq 1 180); do
  curl -sf "$URL/api/scenarios" >/dev/null && break
  kill -0 "$SERVER" 2>/dev/null || fail "the server stopped. The error is shown above. If it says a module is missing, run: .venv/bin/pip install -e '.[dev]'"
  sleep 0.5
done
curl -sf "$URL/api/scenarios" >/dev/null || fail "the server did not answer within 90 seconds."

DASHBOARD=$("$PY" examples/seed_demo_room.py "$URL" indus | grep '^http')
echo
echo "riparia is running. Keep this window open."
echo "  Game:            $URL"
echo "  Documentation:   $URL/docs"
echo "  Demo dashboard:  ${DASHBOARD:-could not be filled; the game still works}"
echo
echo "Press Ctrl+C to stop."
if [ -z "$RIPARIA_NO_BROWSER" ]; then
  [ -n "$DASHBOARD" ] && open "$DASHBOARD"
  open "$URL/docs"
  open "$URL"
fi
wait "$SERVER"
