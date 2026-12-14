#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
export PATH="${HOME}/.local/bin:${PATH}"

cd "$ROOT"

# Prefer compose Postgres if docker is available and container not running
if command -v docker >/dev/null 2>&1; then
  if ! docker compose ps --status running --services 2>/dev/null | grep -qx postgres; then
    echo "Starting PostgreSQL (docker compose)…"
    docker compose up -d postgres
  fi
fi

cd "$ROOT/backend"
if [[ ! -d .venv ]]; then
  uv sync
fi

# Rebuild UI if missing
if [[ ! -f "$ROOT/frontend/dist/index.html" ]]; then
  (cd "$ROOT/frontend" && npm install && npm run build)
fi

exec uv run uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8765}"
