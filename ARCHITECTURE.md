# Chess Analysis Platform — Architecture

> Offline, production-grade chess game review platform inspired by Chess.com Game Review.
> Stack: Next.js + React + TypeScript · FastAPI · SQLite · Stockfish 17 NNUE · Ollama (Qwen3 8B) · Docker · Electron.
>
> **Status: Architecture only. No implementation code.**

---

## 0. Design Goals & Constraints

| Goal | Implication |
|------|-------------|
| **Fully offline** | No external APIs. Stockfish + Ollama run locally. Bundled NNUE weights and model. |
| **Production-grade** | Job queue, retries, caching, migrations, observability, graceful degradation. |
| **Two delivery modes** | (a) Docker Compose for server/self-host; (b) Electron for desktop single-binary. |
| **Reproducible analysis** | Same engine depth + version ⇒ deterministic eval. Cache keyed by `(FEN, depth, engine_version)`. |
| **Responsive UX** | Long analyses are async jobs streamed to the client; UI never blocks. |
| **Explainability** | Engine gives numbers (eval, best line); LLM turns numbers into human coaching prose. |

Key architectural decision: **the engine is the source of truth, the LLM is a narrator.** The LLM never decides move quality — classification is computed deterministically from eval deltas. This keeps the product trustworthy and the LLM output ungameable.

---

## 1. Folder Structure

```
chess-analysis/
├── README.md
├── ARCHITECTURE.md
├── docker-compose.yml
├── docker-compose.dev.yml
├── .env.example
│
├── frontend/                         # Next.js + React + TypeScript
│   ├── package.json
│   ├── next.config.js
│   ├── tsconfig.json
│   ├── public/
│   │   ├── pieces/                   # SVG piece sets
│   │   └── sounds/                   # move/capture/check audio
│   └── src/
│       ├── app/                      # Next.js App Router
│       │   ├── layout.tsx
│       │   ├── page.tsx              # landing / import
│       │   ├── games/
│       │   │   ├── page.tsx          # game library list
│       │   │   └── [gameId]/
│       │   │       └── page.tsx      # game review workspace
│       │   └── api/                  # BFF route handlers (proxy/SSR helpers)
│       ├── components/
│       │   ├── board/                # ChessBoard, PieceLayer, ArrowOverlay
│       │   ├── review/               # EvalBar, MoveList, AccuracyChart, MoveClassBadge
│       │   ├── coach/                # CoachPanel (LLM prose), ChatBox
│       │   ├── import/               # PgnImport, FileDrop
│       │   └── common/               # primitives, layout
│       ├── hooks/                    # useAnalysisStream, useGame, useEngineStatus
│       ├── lib/
│       │   ├── api/                  # typed API client (generated from OpenAPI)
│       │   ├── chess/                # pgn parse, FEN utils (chess.js wrapper)
│       │   └── store/                # Zustand stores (board state, analysis state)
│       ├── types/                    # shared TS types (mirror backend schemas)
│       └── styles/
│
├── backend/                          # FastAPI
│   ├── pyproject.toml
│   ├── alembic.ini
│   ├── migrations/                   # Alembic migration scripts
│   └── app/
│       ├── main.py                   # FastAPI app factory, router mount, lifespan
│       ├── config.py                 # pydantic-settings (env-driven)
│       ├── api/
│       │   └── v1/
│       │       ├── games.py          # import/list/get/delete games
│       │       ├── analysis.py       # start/get/stream analysis jobs
│       │       ├── coach.py          # LLM explanations & chat
│       │       ├── engine.py         # engine health, live position eval
│       │       └── system.py         # health, version, model status
│       ├── core/
│       │   ├── db.py                 # SQLAlchemy engine/session, WAL pragma
│       │   ├── deps.py               # FastAPI dependencies
│       │   ├── errors.py             # exception handlers
│       │   └── events.py             # SSE/event bus
│       ├── models/                   # SQLAlchemy ORM models
│       ├── schemas/                  # Pydantic request/response models
│       ├── services/
│       │   ├── engine/
│       │   │   ├── pool.py           # Stockfish process pool manager
│       │   │   ├── uci.py            # async UCI protocol driver
│       │   │   └── classifier.py     # move classification rules
│       │   ├── llm/
│       │   │   ├── client.py         # Ollama HTTP client
│       │   │   ├── prompts.py        # prompt templates
│       │   │   └── coach.py          # explanation orchestration
│       │   ├── pgn/                  # python-chess import/export
│       │   ├── analysis/             # job orchestration, accuracy/CAPS scoring
│       │   └── cache.py              # eval cache layer
│       ├── workers/
│       │   ├── queue.py              # job queue (in-process or RQ-style)
│       │   └── analysis_worker.py    # consumes analysis jobs
│       └── tests/
│
├── engine/                           # Stockfish assets
│   ├── bin/                          # platform stockfish binaries (or built in Docker)
│   └── nnue/                         # *.nnue weight files
│
├── data/                             # runtime volume (gitignored)
│   ├── app.db                        # SQLite database
│   └── models/                       # Ollama model blobs (when self-hosted volume)
│
├── electron/                         # Electron desktop wrapper
│   ├── package.json
│   ├── main.ts                       # main process: spawn sidecars, window mgmt
│   ├── preload.ts                    # contextBridge IPC surface
│   ├── sidecar/                      # bundled backend + stockfish + ollama launch
│   └── builder.config.js             # electron-builder packaging
│
├── docker/
│   ├── frontend.Dockerfile
│   ├── backend.Dockerfile            # multi-stage; compiles Stockfish
│   ├── stockfish.Dockerfile          # optional standalone engine image
│   └── nginx/                        # reverse proxy config (prod)
│
└── scripts/
    ├── fetch-stockfish.sh            # download/build SF17 + NNUE
    ├── pull-ollama-model.sh          # pull qwen3:8b into volume
    └── seed.py
```

---

## 2. Architecture Diagram

### 2.1 System (Docker / server mode)

```
┌──────────────────────────────────────────────────────────────────────┐
│                              Browser                                   │
│  ┌────────────────────────────────────────────────────────────────┐  │
│  │  Next.js / React (TypeScript)                                    │  │
│  │  Board UI · EvalBar · MoveList · AccuracyChart · CoachPanel      │  │
│  │  Zustand state · typed API client · SSE listener                 │  │
│  └───────────────┬──────────────────────────┬─────────────────────┘  │
└──────────────────┼──────────────────────────┼─────────────────────────┘
            HTTP/REST + JSON            SSE (analysis stream)
                   │                          │
        ┌──────────▼──────────────────────────▼──────────┐
        │              FastAPI Backend                    │
        │  ┌────────────┐  ┌──────────────┐  ┌─────────┐  │
        │  │ API routers│  │ Analysis     │  │ Event   │  │
        │  │ (v1)       │─▶│ Orchestrator │─▶│ Bus/SSE │  │
        │  └────────────┘  └──────┬───────┘  └─────────┘  │
        │   │            ┌────────┴─────────┐             │
        │   │            ▼                  ▼             │
        │   │   ┌──────────────┐    ┌──────────────┐      │
        │   │   │ Engine Pool  │    │  LLM Coach    │      │
        │   │   │ (UCI driver) │    │  service      │      │
        │   │   └──────┬───────┘    └──────┬────────┘      │
        │   ▼          │                   │               │
        │ ┌──────────┐ │                   │               │
        │ │ Eval     │ │                   │               │
        │ │ Cache    │ │                   │               │
        │ └────┬─────┘ │                   │               │
        └──────┼───────┼───────────────────┼───────────────┘
               │       │                   │
        ┌──────▼──┐ ┌──▼────────────┐ ┌────▼──────────────┐
        │ SQLite  │ │ Stockfish 17  │ │  Ollama server    │
        │ (WAL)   │ │ NNUE (xN proc)│ │  (Qwen3 8B)       │
        └─────────┘ └───────────────┘ └───────────────────┘
```

### 2.2 Desktop (Electron mode)

```
┌─────────────────────────────────────────────────────────────┐
│                     Electron Application                      │
│  ┌────────────────────┐        ┌──────────────────────────┐  │
│  │  Renderer process  │  IPC   │   Main process            │  │
│  │  (Next.js export   │◀──────▶│   - window lifecycle      │  │
│  │   served locally)  │        │   - spawns sidecars:      │  │
│  └─────────┬──────────┘        │       • FastAPI (uvicorn) │  │
│            │  localhost:PORT   │       • Stockfish bins    │  │
│            └───────────────────┤       • Ollama runtime    │  │
│                                └────────────┬──────────────┘  │
│   bundled: app.db (userData) · nnue · model blobs            │
└──────────────────────────────────────────────────────────────┘
```

The web frontend and FastAPI backend are **identical** in both modes; Electron simply replaces Docker as the process supervisor and routes to `localhost`.

---

## 3. Database Schema (SQLite)

SQLite in **WAL mode** (`journal_mode=WAL`, `synchronous=NORMAL`) for concurrent reads during long analysis writes. Managed via SQLAlchemy + Alembic migrations.

```
┌─────────────────┐        ┌────────────────────┐        ┌──────────────────┐
│     players      │        │       games        │        │   game_moves      │
├─────────────────┤        ├────────────────────┤        ├──────────────────┤
│ id PK            │   ┌───▶│ id PK              │◀──────┐│ id PK             │
│ name             │   │    │ white_id FK ───────┼───┐   ││ game_id FK ───────┼┐
│ rating           │   │    │ black_id FK ───────┼───┘   ││ ply (int)         ││
│ created_at       │───┘    │ event, site        │       ││ san, uci          ││
└─────────────────┘        │ round, date_played  │       ││ fen_before        ││
                           │ result (1-0/0-1/½)  │       ││ fen_after         ││
                           │ eco, opening_name   │       ││ clock_ms          ││
                           │ pgn_raw (text)      │       │└──────────────────┘│
                           │ time_control        │       │                    │
                           │ source (import/...) │       └────────────────────┘
                           │ imported_at         │
                           └─────────┬──────────┘
                                     │ 1:1
                          ┌──────────▼───────────────┐
                          │      analyses             │
                          ├───────────────────────────┤
                          │ id PK                     │
                          │ game_id FK (unique)       │
                          │ engine_version           │
                          │ nnue_id                  │
                          │ depth / multipv / threads│
                          │ status (queued/running/  │
                          │   done/failed)           │
                          │ white_accuracy (float)   │
                          │ black_accuracy (float)   │
                          │ white_caps, black_caps   │
                          │ progress (0..1)          │
                          │ error_msg                │
                          │ started_at, finished_at  │
                          └──────────┬───────────────┘
                                     │ 1:N
                          ┌──────────▼─────────────────────┐
                          │       move_evaluations          │
                          ├─────────────────────────────────┤
                          │ id PK                           │
                          │ analysis_id FK                  │
                          │ game_move_id FK                 │
                          │ ply                             │
                          │ eval_cp (int, white POV)        │
                          │ mate_in (nullable int)          │
                          │ best_move_uci                   │
                          │ best_line (json: pv moves)      │
                          │ played_eval_cp                  │
                          │ cp_loss (int)                   │
                          │ classification (enum)           │  ← brilliant/great/best/
                          │ is_book (bool)                  │     excellent/good/inaccuracy/
                          │ win_prob_before (float)         │     mistake/blunder/miss
                          │ win_prob_after (float)          │
                          └──────────┬──────────────────────┘
                                     │ 1:0..1
                          ┌──────────▼─────────────────────┐
                          │      move_explanations          │   (LLM output, lazy)
                          ├─────────────────────────────────┤
                          │ id PK                           │
                          │ move_evaluation_id FK (unique)  │
                          │ model (qwen3:8b)                │
                          │ prompt_hash                     │
                          │ text (markdown)                 │
                          │ tokens, latency_ms              │
                          │ created_at                      │
                          └─────────────────────────────────┘

┌────────────────────────────────────┐   ┌──────────────────────────────────┐
│            eval_cache               │   │          analysis_jobs            │
├────────────────────────────────────┤   ├──────────────────────────────────┤
│ fen_hash PK (sha1 of FEN+params)    │   │ id PK                            │
│ fen                                 │   │ analysis_id FK                   │
│ depth, multipv, engine_version      │   │ type (full_game/single_pos/...)  │
│ eval_cp, mate_in                    │   │ priority, attempts               │
│ best_move_uci, pv_json              │   │ status, payload_json             │
│ hit_count, created_at               │   │ created_at, locked_at            │
└────────────────────────────────────┘   └──────────────────────────────────┘

┌──────────────────────────┐
│      chat_messages        │  (coach chat per game, optional)
├──────────────────────────┤
│ id PK · game_id FK        │
│ role (user/assistant)     │
│ content · ply_context     │
│ created_at                │
└──────────────────────────┘
```

**Indexing:** `game_moves(game_id, ply)`, `move_evaluations(analysis_id, ply)`, `eval_cache(fen_hash)` unique, `games(imported_at)`, `analyses(status)`.

**`eval_cache` is the performance keystone** — re-analyzing the same opening positions or re-running a game hits cache instead of the engine.

---

## 4. API Design

REST + JSON, versioned under `/api/v1`. Long-running analysis is an **async job** with an SSE stream. OpenAPI schema generated by FastAPI → typed client for the frontend.

### Games
| Method | Path | Purpose |
|--------|------|---------|
| `POST` | `/api/v1/games/import` | Import one or many games from a PGN string/file. Returns created game IDs. |
| `GET`  | `/api/v1/games` | Paginated library list (filters: player, result, date, opening). |
| `GET`  | `/api/v1/games/{id}` | Full game with moves and (if present) analysis summary. |
| `GET`  | `/api/v1/games/{id}/pgn` | Export PGN (optionally with eval annotations). |
| `DELETE` | `/api/v1/games/{id}` | Delete game + cascade analysis. |

### Analysis
| Method | Path | Purpose |
|--------|------|---------|
| `POST` | `/api/v1/games/{id}/analyze` | Start full-game review job. Body: `{depth, multipv, threads}`. Returns `analysis_id` + `job_id`. Idempotent if cached. |
| `GET`  | `/api/v1/analysis/{id}` | Analysis status + summary (accuracy, CAPS, per-move evals when done). |
| `GET`  | `/api/v1/analysis/{id}/stream` | **SSE**: live progress events `{ply, eval, classification, progress}`. |
| `GET`  | `/api/v1/analysis/{id}/moves` | Full per-move evaluation list. |
| `DELETE` | `/api/v1/analysis/{id}` | Cancel/discard. |

### Engine (live / ad-hoc)
| Method | Path | Purpose |
|--------|------|---------|
| `POST` | `/api/v1/engine/evaluate` | Evaluate an arbitrary FEN: `{fen, depth, multipv}` → eval + best lines. Cache-aware. |
| `GET`  | `/api/v1/engine/status` | Engine pool health, busy/idle workers, SF version, NNUE id. |

### Coach (LLM)
| Method | Path | Purpose |
|--------|------|---------|
| `POST` | `/api/v1/coach/explain` | Explain a move: `{move_evaluation_id}` → streamed prose. Cached in `move_explanations`. |
| `POST` | `/api/v1/coach/summary` | Whole-game narrative (key moments, turning points). |
| `POST` | `/api/v1/coach/chat` | Q&A about a position: `{game_id, ply, message}` → streamed answer. |
| `GET`  | `/api/v1/coach/status` | Ollama health + loaded model. |

### System
| Method | Path | Purpose |
|--------|------|---------|
| `GET` | `/api/v1/system/health` | Liveness/readiness (db, engine, ollama). |
| `GET` | `/api/v1/system/version` | App, engine, model, schema versions. |

**Conventions:** Problem-details error bodies (`{type, title, detail, status}`); cursor pagination; ETag on immutable analysis results; streaming endpoints use SSE (LLM token stream + analysis progress) — chosen over WebSockets for simplicity and one-way flow.

---

## 5. Data Flow Design

### 5.1 Import → Analyze → Review (happy path)

```
1. User drops PGN
   Frontend ──POST /games/import──▶ PGN service (python-chess)
                                    parses headers + moves,
                                    splits multi-game, computes FEN per ply
                                    └─▶ INSERT games, game_moves, players
   ◀── game IDs

2. User clicks "Analyze"
   Frontend ──POST /games/{id}/analyze──▶ Analysis Orchestrator
        creates analyses(status=queued) + analysis_job
        enqueues to worker queue
   ◀── {analysis_id, job_id}
   Frontend opens SSE: GET /analysis/{id}/stream

3. Worker consumes job (per ply, in game order):
        for each position:
          ├─ check eval_cache[fen_hash]?  hit ──▶ reuse
          └─ miss ──▶ Engine Pool.acquire()
                       UCI: position fen / go depth N (multipv)
                       ◀─ eval_cp, mate, best_move, pv
                       write eval_cache
          compute cp_loss = best_eval - played_eval
          classify move (deterministic rules + win-prob model)
          INSERT move_evaluations
          publish SSE event {ply, eval, classification, progress}

4. On completion:
        aggregate per-side accuracy + CAPS
        UPDATE analyses(status=done, accuracies, finished_at)
        publish SSE 'done'
   Frontend renders EvalBar, AccuracyChart, MoveList with badges.

5. Lazy coaching (on demand, not during analysis):
   User selects a move ──POST /coach/explain {move_evaluation_id}
        Coach service builds prompt from structured facts
          (position, played vs best, cp_loss, classification, motifs)
        ──▶ Ollama (Qwen3 8B) ──stream tokens──▶ SSE ──▶ CoachPanel
        cache result in move_explanations (keyed by prompt_hash)
```

### 5.2 Move classification (deterministic, engine-driven)

```
cp_loss = eval(best_move) − eval(played_move)      [centipawns, mover's POV]
Δwin     = winprob(before) − winprob(after)         [logistic of eval]

Rules (illustrative thresholds, tuned in classifier.py):
  is_book (in opening DB)              → Book
  played == best & low alt-quality     → Best
  played == best & only move / sac     → Great / Brilliant (gated by material sac + still winning)
  Δwin small                           → Excellent / Good
  Δwin moderate                        → Inaccuracy
  Δwin large                           → Mistake
  Δwin severe / hangs winning pos      → Blunder
  failed to punish opp blunder         → Miss
```

The LLM is **never** in this loop — classification is reproducible and testable. The LLM only explains the already-computed verdict. This is the central trust boundary of the product.

### 5.3 Concurrency & backpressure

- **Engine Pool**: N persistent Stockfish processes (N ≈ cores − 1). Jobs acquire a worker, run UCI, release. A single analysis can fan plies across workers.
- **Ollama**: serialized/limited concurrency (model is RAM-heavy); coach requests queued with a small semaphore.
- **Queue**: in-process async queue (server mode can swap to RQ/Redis if scaled). Jobs are resumable — progress persisted per ply so a crash resumes mid-game.

---

## 6. Docker Architecture

```
docker-compose.yml
├── frontend        Next.js (standalone build) :3000
│      depends_on: backend
│
├── backend         FastAPI + uvicorn :8000
│      build: docker/backend.Dockerfile (multi-stage:
│             stage 1 builds Stockfish 17 from source,
│             stage 2 python slim + SF binary + NNUE)
│      volumes:  data:/data        (sqlite + caches)
│                engine_nnue:/engine/nnue
│      env:      OLLAMA_HOST=http://ollama:11434
│                DB_URL=sqlite:////data/app.db
│      depends_on: ollama (healthcheck)
│
├── ollama          ollama/ollama :11434
│      volumes:  ollama_models:/root/.ollama
│      (init/sidecar runs `ollama pull qwen3:8b` once)
│      deploy: optional GPU reservation
│
└── nginx (prod)    reverse proxy :80/443
       routes /api → backend, / → frontend, SSE pass-through (buffering off)

volumes: data, ollama_models, engine_nnue
networks: internal bridge (only nginx exposed in prod)
```

**Key choices**
- Stockfish compiled in a build stage with `-march` tuned for the target; NNUE weights baked into the image or mounted via volume.
- Ollama as a **separate service** so the model loads once and persists across backend restarts; backend talks to it over the internal network.
- SSE through nginx requires `proxy_buffering off` and disabled read timeouts.
- `docker-compose.dev.yml` overlays hot-reload (uvicorn `--reload`, Next dev server, bind mounts).
- One named volume for `data/` keeps the SQLite DB + eval cache durable across rebuilds.

---

## 7. Module-by-Module Explanation

### Frontend

| Module | Responsibility |
|--------|----------------|
| `app/games/[gameId]/page.tsx` | The review workspace — composes board, eval bar, move list, accuracy chart, coach panel. Subscribes to the analysis SSE stream. |
| `components/board/` | Pure board rendering + interaction (drag, click-to-move, arrows/highlights for best move). Stateless; driven by FEN + overlay props. |
| `components/review/EvalBar` | Visualizes `eval_cp`/mate as a vertical bar; animates as the user scrubs plies. |
| `components/review/MoveList` | Move table with classification badges (brilliant…blunder); clicking a move seeks the board + loads its evaluation. |
| `components/review/AccuracyChart` | Per-move win-probability graph; marks turning points. |
| `components/coach/CoachPanel` | Renders streamed LLM prose for the selected move; chat box for follow-up questions. |
| `hooks/useAnalysisStream` | Opens SSE, reduces progress events into the analysis store, handles reconnect. |
| `lib/chess/` | Wraps `chess.js` for client-side legality, SAN/FEN, navigation (no engine here). |
| `lib/store/` | Zustand stores: `boardStore` (current ply, orientation), `analysisStore` (evals, status). |
| `lib/api/` | Typed fetch client generated from the backend OpenAPI schema — single source of truth for request/response types. |

### Backend — API layer
| Module | Responsibility |
|--------|----------------|
| `api/v1/games.py` | Import (delegates to PGN service), CRUD, PGN export. Thin controllers; logic in services. |
| `api/v1/analysis.py` | Create/track analysis jobs; expose SSE stream from the event bus. |
| `api/v1/coach.py` | Orchestrate LLM explanations/summaries/chat; stream tokens. |
| `api/v1/engine.py` | Ad-hoc FEN evaluation and engine health. |
| `api/v1/system.py` | Health/readiness aggregating sub-system checks. |

### Backend — services
| Module | Responsibility |
|--------|----------------|
| `services/pgn/` | python-chess based parsing/validation; multi-game splitting; per-ply FEN computation; opening (ECO) detection. |
| `services/engine/pool.py` | Lifecycle of N Stockfish processes: spawn, warm (load NNUE, set threads/hash), health-check, restart on crash, acquire/release. |
| `services/engine/uci.py` | Async UCI protocol: `position`, `go depth`, parse `info`/`bestmove`, multipv handling, timeouts. |
| `services/engine/classifier.py` | Deterministic move classification from cp_loss + win-prob deltas; book detection; brilliant/great gating (sacrifice + still-winning). |
| `services/analysis/` | Orchestrates a full-game review: iterate plies, cache lookups, dispatch to engine pool, persist evaluations, aggregate accuracy & CAPS, emit progress events. |
| `services/cache.py` | Read/write `eval_cache` keyed by `sha1(fen + depth + multipv + engine_version)`. The main lever for speed and determinism. |
| `services/llm/client.py` | Ollama HTTP client (generate/chat, streaming, timeouts, model-loaded check). |
| `services/llm/prompts.py` | Versioned prompt templates that inject **structured engine facts** (no raw "guess the eval"); enforces the engine-as-truth boundary. |
| `services/llm/coach.py` | Builds prompts from a move's structured data, streams completion, caches by `prompt_hash`, falls back gracefully if Ollama is down. |

### Backend — infra
| Module | Responsibility |
|--------|----------------|
| `core/db.py` | SQLAlchemy engine + session factory; sets WAL/pragmas; SQLite tuned for concurrent read + serialized write. |
| `core/events.py` | In-process pub/sub event bus bridging workers → SSE endpoints. |
| `workers/queue.py` | Async job queue; priority, retries with backoff, per-ply resumability. |
| `workers/analysis_worker.py` | Long-running consumer that executes analysis jobs against the engine pool. |
| `models/` & `schemas/` | ORM tables vs. Pydantic DTOs; schemas are the contract surfaced via OpenAPI. |
| `migrations/` | Alembic — versioned schema evolution, safe upgrades for desktop users' existing DBs. |

### Electron
| Module | Responsibility |
|--------|----------------|
| `electron/main.ts` | App lifecycle; spawns FastAPI (bundled uvicorn), Stockfish binaries, and Ollama as child processes ("sidecars"); manages ports; graceful shutdown. |
| `electron/preload.ts` | `contextBridge` exposing a minimal, safe IPC surface (file open dialogs, app paths) — no Node access in the renderer. |
| `electron/sidecar/` | Platform-specific launch scripts + bundled binaries; resolves `userData` for the SQLite DB and model storage. |
| `builder.config.js` | electron-builder targets (mac/win/linux), code signing, bundling NNUE + model strategy (download-on-first-run vs. bundled). |

### Engine & data assets
| Module | Responsibility |
|--------|----------------|
| `engine/bin`, `engine/nnue` | Stockfish 17 binaries and NNUE weights; `scripts/fetch-stockfish.sh` builds/downloads them reproducibly. |
| `data/` | Runtime volume: SQLite DB, eval cache lives inside it, optional model blobs. Gitignored, backed by a Docker named volume / Electron userData. |

---

## 8. Cross-Cutting Concerns

- **Observability**: structured logs (job id, ply, engine worker id), per-stage timing metrics, `/system/health` aggregating db + engine pool + ollama readiness.
- **Graceful degradation**: if Ollama is down, analysis still fully works (numbers, classifications, charts) — only coaching prose is unavailable, surfaced as a soft banner.
- **Determinism & testability**: classifier and accuracy scoring are pure functions over engine output → unit-testable with fixtures; engine pinned by version + NNUE id recorded per analysis.
- **Security (desktop)**: renderer sandboxed, `contextIsolation` on, no remote code; backend bound to localhost only.
- **Migrations**: Alembic guarantees a desktop user's existing DB upgrades cleanly across app versions.
- **Scaling path**: the in-process queue and SQLite are sufficient for single-user/self-host; the seams (queue interface, cache interface) allow swapping to Redis/Postgres without touching API or UI layers.

---

## 9. Open Decisions (flagged for implementation phase)

1. **Win-probability model**: exact logistic mapping from centipawns → win% (affects classification thresholds). Needs calibration data.
2. **Brilliant/Great criteria**: precise sacrifice + still-winning gates to match user expectations.
3. **Model packaging for Electron**: bundle ~5GB Qwen3 8B vs. download-on-first-run (size vs. offline-out-of-box tradeoff).
4. **Queue backend**: in-process asyncio queue (simplest, chosen default) vs. RQ/Redis (needed only if multi-user server scaling materializes).
5. **Opening book source** for `is_book` detection (bundled ECO/Polyglot).
```
