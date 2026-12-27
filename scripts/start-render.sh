#!/usr/bin/env bash
set -euo pipefail
test -n "${DATABASE_URL:-}" || { echo 'DATABASE_URL is required'; exit 1; }
test -n "${JWT_SECRET:-}" || { echo 'JWT_SECRET is required'; exit 1; }
export PORT="${PORT:-10000}"
retry() {
  local attempt=1
  until "$@"; do
    if [ "$attempt" -ge 5 ]; then echo "Startup step failed after 5 attempts: $1"; return 1; fi
    echo "Startup step failed: $1 (attempt $attempt/5); retrying"
    sleep $((attempt * 2))
    attempt=$((attempt + 1))
  done
}
retry alembic upgrade head
retry python -m backend.scripts.seed
exec uvicorn backend.app.main:app --host 0.0.0.0 --port "${PORT:-10000}" --proxy-headers
