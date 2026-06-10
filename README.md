# Chess Analysis Platform

An offline, production-grade chess game-review platform (à la Chess.com Game
Review). Import a PGN, get a full engine review with move classifications,
accuracy/ACPL, evaluation graph, tactical-motif detection, auto-generated
puzzles, and a **local** AI coach. **No cloud APIs — everything runs on your
machine.**

- **Backend:** FastAPI · SQLite · Stockfish (UCI/NNUE) · Ollama (Qwen3 8B)
- **Frontend:** Next.js · React · TypeScript · TailwindCSS · react-chessboard · Recharts
- See [`ARCHITECTURE.md`](./ARCHITECTURE.md) for the full design.

---

## Quick start (Ubuntu)

```bash
./install.sh        # system deps, Python venv, npm install, DB migrations
./startup.sh        # runs backend (:8000) + frontend (:3000)
```

Then open **http://localhost:3000**. API docs live at **http://localhost:8000/docs**.

The AI coach is optional. To enable it, install Ollama and pull the model:

```bash
curl -fsSL https://ollama.com/install.sh | sh
ollama pull qwen3:8b
```

(Without Ollama, analysis/puzzles/reports all still work — only the LLM
explanations are unavailable, surfaced as a soft "offline" state.)

### Docker (alternative)

```bash
docker compose up --build
docker compose exec ollama ollama pull qwen3:8b   # one-time, for the coach
```

---

## Prerequisites

| Tool | Ubuntu package / source | Notes |
|------|------------------------|-------|
| Python ≥ 3.11 | `python3 python3-venv python3-pip` | backend |
| Node ≥ 18.17 | nodesource / nvm | frontend |
| Stockfish | `stockfish` (apt) | NNUE-enabled; `install.sh` auto-detects the path |
| Ollama | ollama.com/install.sh | optional — local AI coach |

`install.sh` installs the apt packages for you.

---

## Manual run

**Backend**
```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # then edit if needed
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

**Frontend**
```bash
cd frontend
npm install
cp .env.local.example .env.local
npm run dev                   # http://localhost:3000
```

---

## Environment variables

### Backend (`backend/.env`)

| Variable | Default | Purpose |
|----------|---------|---------|
| `APP_ENV` | `development` | `development` \| `production` \| `test` |
| `DEBUG` | `true` | enable reload / verbose errors |
| `LOG_LEVEL` / `LOG_JSON` | `INFO` / `false` | logging level / JSON logs |
| `HOST` / `PORT` | `0.0.0.0` / `8000` | bind address |
| `CORS_ORIGINS` | `http://localhost:3000` | comma-separated allowed origins |
| `DB_PATH` | `./data/app.db` | SQLite file (WAL mode) |
| `ENGINE_BINARY_PATH` | `stockfish` | path to Stockfish (auto-set by `install.sh`) |
| `ENGINE_NNUE_PATH` | _(empty)_ | external `.nnue`; empty = embedded net |
| `ENGINE_DEFAULT_DEPTH` | `18` | search depth |
| `ENGINE_DEFAULT_MULTIPV` | `3` | candidate lines (top moves) |
| `ENGINE_DEFAULT_THREADS` | `1` | threads per engine |
| `ENGINE_HASH_MB` | `128` | engine hash table |
| `ENGINE_POOL_SIZE` | `2` | concurrent engine processes |
| `ANALYSIS_WORKERS` | `1` | concurrent games analysed |
| `OLLAMA_HOST` | `http://localhost:11434` | local Ollama server |
| `OLLAMA_MODEL` | `qwen3:8b` | default coach model |
| `OLLAMA_AUTO_PULL` | `false` | pull missing models on demand |

Supported coach models: **Qwen3 8B** (default), Qwen3 14B, Llama 3.1 8B, Gemma 3.

### Frontend (`frontend/.env.local`)

| Variable | Default | Purpose |
|----------|---------|---------|
| `NEXT_PUBLIC_API_BASE` | `http://localhost:8000/api/v1` | backend base URL (used by the browser) |

---

## Project layout

```
chess/
├── ARCHITECTURE.md          # full system design
├── README.md
├── install.sh               # Ubuntu installer
├── startup.sh               # run backend + frontend
├── docker-compose.yml
├── docker/                  # backend.Dockerfile, frontend.Dockerfile
├── backend/                 # FastAPI app (see app/), migrations, requirements.txt
└── frontend/                # Next.js app (see src/)
```

---

## How it works

1. **Import** a PGN (paste / upload / drag-and-drop) → games + moves stored.
2. **Analyze** (auto-triggered on the review page, idempotent): a background
   worker walks every ply through a pooled Stockfish, cached by FEN.
3. **Classify** each move deterministically (Book … Brilliant … Blunder, incl.
   Great / Missed-win) from win-probability deltas — the engine is the source of
   truth; the LLM only narrates.
4. **Review**: accuracy/ACPL, evaluation graph, tactical motifs, auto-mined
   puzzles, and five report types — plus on-demand local AI coaching.
