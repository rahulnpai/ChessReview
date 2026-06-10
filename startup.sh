#!/usr/bin/env bash
#
# Start the backend (FastAPI/uvicorn) and frontend (Next.js) together.
# Applies DB migrations first; Ctrl+C cleanly stops both.
#
# Env overrides:  BACKEND_PORT (8000), FRONTEND_PORT (3000), MODE (dev|prod)
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_PORT="${BACKEND_PORT:-8000}"
FRONTEND_PORT="${FRONTEND_PORT:-3000}"
MODE="${MODE:-dev}"

pids=()
cleanup() {
  echo ""
  echo "Stopping..."
  for p in "${pids[@]:-}"; do kill "$p" 2>/dev/null || true; done
}
trap cleanup EXIT INT TERM

# ── Backend ───────────────────────────────────────────────────
cd "$ROOT/backend"
if [ ! -d .venv ]; then
  echo "Backend not installed. Run ./install.sh first."
  exit 1
fi
# shellcheck disable=SC1091
source .venv/bin/activate
[ -f .env ] || cp .env.example .env
echo "Applying database migrations..."
alembic upgrade head
echo "Starting backend on :$BACKEND_PORT"
uvicorn app.main:app --host 0.0.0.0 --port "$BACKEND_PORT" &
pids+=($!)

# ── Frontend ──────────────────────────────────────────────────
cd "$ROOT/frontend"
if [ ! -d node_modules ]; then
  echo "Frontend not installed. Run ./install.sh first."
  exit 1
fi
[ -f .env.local ] || cp .env.local.example .env.local
echo "Starting frontend on :$FRONTEND_PORT ($MODE)"
if [ "$MODE" = "prod" ]; then
  npm run build
  PORT="$FRONTEND_PORT" npm run start &
else
  PORT="$FRONTEND_PORT" npm run dev &
fi
pids+=($!)

echo ""
echo "  Frontend:  http://localhost:$FRONTEND_PORT"
echo "  Backend:   http://localhost:$BACKEND_PORT/docs"
echo "  (Ctrl+C to stop)"
wait
