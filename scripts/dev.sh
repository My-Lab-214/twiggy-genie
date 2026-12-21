#!/usr/bin/env bash
set -euo pipefail

if [ -f backend/app/main.py ]; then
  export VITE_DEV_API_TARGET=http://127.0.0.1:8000
  .venv/bin/alembic upgrade head
  .venv/bin/python -m backend.scripts.seed
  .venv/bin/uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --reload &
else
  export VITE_DEV_API_TARGET=http://127.0.0.1:3000
  node backend/server.js &
fi
backend_pid=$!

(cd frontend && npm run dev) &
frontend_pid=$!

trap 'kill "$backend_pid" "$frontend_pid" 2>/dev/null || true' EXIT INT TERM
echo 'Open forwarded port 5173 in your Codespaces Ports panel.'
wait -n "$backend_pid" "$frontend_pid"
