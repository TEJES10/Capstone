#!/usr/bin/env bash
# One-command launcher for Mac/Linux. Starts backend + frontend in parallel.
set -e

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

echo "==> Bringing up BioGuard (Backend on :8000, Frontend on :5173)"

# ----- Backend -----
cd "$ROOT/backend"
if [ ! -d "venv" ]; then
  echo "==> Creating Python venv"
  python3 -m venv venv
fi
source venv/bin/activate
pip install -q --upgrade pip
pip install -q -r requirements.txt

(uvicorn main:app --reload --port 8000 --host 0.0.0.0) &
BACKEND_PID=$!
echo "==> Backend started (pid=$BACKEND_PID)"

# ----- Frontend -----
cd "$ROOT/frontend"
if [ ! -d "node_modules" ]; then
  echo "==> Installing npm packages"
  npm install
fi
(npm run dev) &
FRONTEND_PID=$!
echo "==> Frontend started (pid=$FRONTEND_PID)"

# Cleanup on Ctrl-C
cleanup() {
  echo
  echo "==> Stopping…"
  kill $BACKEND_PID $FRONTEND_PID 2>/dev/null || true
  wait 2>/dev/null
  exit 0
}
trap cleanup INT TERM

echo
echo "============================================================"
echo "  Open http://localhost:5173 in your browser"
echo "  API docs at http://localhost:8000/docs"
echo "  Press Ctrl-C to stop both servers"
echo "============================================================"
wait
