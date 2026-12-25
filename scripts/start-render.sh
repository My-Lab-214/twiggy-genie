#!/usr/bin/env bash
set -euo pipefail
test -n "${DATABASE_URL:-}" || { echo 'DATABASE_URL is required'; exit 1; }
test -n "${JWT_SECRET:-}" || { echo 'JWT_SECRET is required'; exit 1; }
alembic upgrade head
python -m backend.scripts.seed
exec uvicorn backend.app.main:app --host 0.0.0.0 --port "${PORT:-10000}" --proxy-headers
