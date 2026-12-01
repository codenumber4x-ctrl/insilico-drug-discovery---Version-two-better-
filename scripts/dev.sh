#!/usr/bin/env bash
# One-command dev stack for OpenForge-CADD.
#
# Starts the API + the Vite GUI with everything wired so the buttons actually
# work. Uses SQLite + direct (synchronous) adapter invocation, so it needs
# NO Docker, NO Postgres, and NO Redis — just the solved micromamba envs and
# Node. Press Ctrl-C to stop everything.
#
# For the full production-shaped stack (Postgres + Redis + Celery workers), use
# `make infra-up && make migrate` and run `make api` / `make worker-*` instead.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

export PATH="$HOME/.local/bin:/opt/node22/bin:$PATH"
MAMBA="$(command -v micromamba || echo "$HOME/.local/bin/micromamba")"
export MAMBA_ROOT_PREFIX="${MAMBA_ROOT_PREFIX:-$ROOT/.micromamba}"

# Zero-dependency defaults (override by exporting before running).
export OPENFORGE_DATABASE_URL="${OPENFORGE_DATABASE_URL:-sqlite:///$ROOT/data/openforge.db}"
export OPENFORGE_ARTIFACT_ROOT="${OPENFORGE_ARTIFACT_ROOT:-$ROOT/data/artifacts}"
export OPENFORGE_MICROMAMBA_BIN="${OPENFORGE_MICROMAMBA_BIN:-$MAMBA}"
export OPENFORGE_MAMBA_ROOT_PREFIX="${OPENFORGE_MAMBA_ROOT_PREFIX:-$MAMBA_ROOT_PREFIX}"
export OPENFORGE_P2RANK_HOME="${OPENFORGE_P2RANK_HOME:-$ROOT/third_party/p2rank_2.4.2}"
export OPENFORGE_AIZYNTH_DATA="${OPENFORGE_AIZYNTH_DATA:-$ROOT/aizynth_data}"

echo "OpenForge-CADD dev stack"
echo "  DB:        $OPENFORGE_DATABASE_URL"
echo "  artifacts: $OPENFORGE_ARTIFACT_ROOT"
echo

if [ ! -d "$MAMBA_ROOT_PREFIX/envs/openforge-api" ]; then
  echo "ERROR: openforge-api env not found. Run 'make setup-envs' first." >&2
  exit 1
fi

# Create tables + seed demo data (idempotent).
echo "[dev] preparing database + demo data..."
( cd backend && "$MAMBA" run -n openforge-api python -m app.seed ) || {
  echo "ERROR: database init failed." >&2; exit 1; }

PIDS=()
cleanup() {
  echo; echo "[dev] shutting down..."
  for p in "${PIDS[@]:-}"; do kill "$p" 2>/dev/null || true; done
  pkill -f "uvicorn app.main:app" 2>/dev/null || true
  pkill -f "vite" 2>/dev/null || true
}
trap cleanup INT TERM EXIT

echo "[dev] starting API on http://localhost:8000 ..."
( cd backend && exec "$MAMBA" run -n openforge-api \
    uvicorn app.main:app --host 127.0.0.1 --port 8000 ) &
PIDS+=($!)

echo "[dev] starting GUI on http://localhost:5173 ..."
( cd frontend && [ -d node_modules ] || npm install; exec npm run dev ) &
PIDS+=($!)

echo
echo "────────────────────────────────────────────────────────"
echo "  GUI:  http://localhost:5173"
echo "  API:  http://localhost:8000/docs"
echo "  Ctrl-C to stop."
echo "────────────────────────────────────────────────────────"
wait
