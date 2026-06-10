# Backend image: FastAPI + Stockfish. Build context = repo root.
FROM python:3.12-slim

# Stockfish (NNUE-enabled) from Debian repos.
RUN apt-get update \
    && apt-get install -y --no-install-recommends stockfish \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ .

ENV DB_PATH=/data/app.db \
    ENGINE_BINARY_PATH=/usr/games/stockfish \
    OLLAMA_HOST=http://ollama:11434 \
    CORS_ORIGINS=http://localhost:3000
RUN mkdir -p /data

EXPOSE 8000
# Apply migrations, then serve.
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
