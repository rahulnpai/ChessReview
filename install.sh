#!/usr/bin/env bash
#
# One-shot installer for Ubuntu Linux.
#   - System packages: python3 venv/pip, Stockfish, curl
#   - Backend: virtualenv + Python deps + .env + DB migrations
#   - Frontend: npm install + .env.local
#   - Ollama (local AI coach): detected; model pulled with PULL_MODEL=1
#
# Usage:   ./install.sh            (skip the ~5GB model download)
#          PULL_MODEL=1 ./install.sh
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
say() { printf "\n\033[1;36m== %s ==\033[0m\n" "$1"; }

say "System packages"
if command -v apt-get >/dev/null 2>&1; then
  sudo apt-get update -y
  sudo apt-get install -y python3 python3-venv python3-pip stockfish curl
else
  echo "apt-get not found — install python3, python3-venv, stockfish, curl manually."
fi

# Locate the Stockfish binary (Ubuntu installs it to /usr/games).
SF="$(command -v stockfish || true)"
[ -z "$SF" ] && [ -x /usr/games/stockfish ] && SF=/usr/games/stockfish
echo "Stockfish: ${SF:-NOT FOUND}"

say "Backend"
cd "$ROOT/backend"
python3 -m venv .venv
# shellcheck disable=SC1091
source .venv/bin/activate
pip install --upgrade pip >/dev/null
pip install -r requirements.txt
[ -f .env ] || cp .env.example .env
if [ -n "$SF" ]; then
  if grep -q '^ENGINE_BINARY_PATH=' .env; then
    sed -i "s|^ENGINE_BINARY_PATH=.*|ENGINE_BINARY_PATH=$SF|" .env
  else
    echo "ENGINE_BINARY_PATH=$SF" >> .env
  fi
fi
echo "Applying database migrations..."
alembic upgrade head
deactivate

say "Frontend"
cd "$ROOT/frontend"
npm install
[ -f .env.local ] || cp .env.local.example .env.local

say "Ollama (local AI coach)"
if ! command -v ollama >/dev/null 2>&1; then
  echo "Ollama not installed (the coach is optional; analysis works without it)."
  echo "Install with:  curl -fsSL https://ollama.com/install.sh | sh"
else
  echo "Ollama detected."
  if [ "${PULL_MODEL:-0}" = "1" ]; then
    echo "Pulling default model qwen3:8b (~5GB)..."
    ollama pull qwen3:8b || echo "Model pull failed — pull it later with: ollama pull qwen3:8b"
  else
    echo "Pull the default model with:  ollama pull qwen3:8b"
    echo "(or re-run:  PULL_MODEL=1 ./install.sh )"
  fi
fi

say "Done"
echo "Start the app with:  ./startup.sh"
