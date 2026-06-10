"""Async Ollama HTTP client — a thin local-inference wrapper.

Talks to a locally running Ollama server over HTTP. No cloud calls. Supports
the endpoints we need: ``/api/tags`` (list), ``/api/generate`` (single-turn,
stream or not), ``/api/chat`` (multi-turn), and ``/api/pull`` (download a model).

The underlying ``httpx.AsyncClient`` can be injected, which keeps the client
unit-testable against an in-process fake (ASGI transport) with no network.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator

import httpx

from app.core.logging import get_logger

logger = get_logger(__name__)


class OllamaError(RuntimeError):
    """Raised when the Ollama server is unreachable or returns an error."""


class OllamaClient:
    def __init__(
        self,
        host: str,
        timeout: float = 120.0,
        *,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._host = host.rstrip("/")
        self._own_client = client is None
        self._client = client or httpx.AsyncClient(base_url=self._host, timeout=timeout)

    async def aclose(self) -> None:
        if self._own_client:
            await self._client.aclose()

    # ── introspection ────────────────────────────────────────────

    async def version(self) -> str | None:
        try:
            r = await self._client.get("/api/version")
            r.raise_for_status()
            return r.json().get("version")
        except (httpx.HTTPError, ValueError):
            return None

    async def list_models(self) -> list[str]:
        """Names of locally installed models (e.g. ``qwen3:8b``)."""
        try:
            r = await self._client.get("/api/tags")
            r.raise_for_status()
        except httpx.HTTPError as exc:
            raise OllamaError(f"cannot reach Ollama at {self._host}: {exc}") from exc
        return [m.get("name", "") for m in r.json().get("models", [])]

    async def is_reachable(self) -> bool:
        try:
            await self.list_models()
            return True
        except OllamaError:
            return False

    # ── generation ───────────────────────────────────────────────

    def _gen_payload(
        self, model: str, prompt: str, system: str | None, options: dict, keep_alive: str, stream: bool
    ) -> dict:
        payload: dict = {"model": model, "prompt": prompt, "stream": stream, "options": options}
        if system:
            payload["system"] = system
        if keep_alive:
            payload["keep_alive"] = keep_alive
        return payload

    async def generate(
        self,
        model: str,
        prompt: str,
        system: str | None = None,
        options: dict | None = None,
        keep_alive: str = "5m",
    ) -> dict:
        """Single-turn completion (non-streaming). Returns the raw Ollama JSON."""
        payload = self._gen_payload(model, prompt, system, options or {}, keep_alive, False)
        try:
            r = await self._client.post("/api/generate", json=payload)
            r.raise_for_status()
            return r.json()
        except httpx.HTTPError as exc:
            raise OllamaError(f"generate failed: {exc}") from exc

    async def stream_generate(
        self,
        model: str,
        prompt: str,
        system: str | None = None,
        options: dict | None = None,
        keep_alive: str = "5m",
    ) -> AsyncIterator[str]:
        """Single-turn completion, yielding response token chunks as they arrive."""
        payload = self._gen_payload(model, prompt, system, options or {}, keep_alive, True)
        try:
            async with self._client.stream("POST", "/api/generate", json=payload) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    if not line.strip():
                        continue
                    data = json.loads(line)
                    chunk = data.get("response")
                    if chunk:
                        yield chunk
                    if data.get("done"):
                        break
        except httpx.HTTPError as exc:
            raise OllamaError(f"stream generate failed: {exc}") from exc

    async def chat(
        self,
        model: str,
        messages: list[dict],
        options: dict | None = None,
        keep_alive: str = "5m",
    ) -> dict:
        """Multi-turn chat (non-streaming). ``messages`` = [{role, content}, ...]."""
        payload = {
            "model": model,
            "messages": messages,
            "stream": False,
            "options": options or {},
            "keep_alive": keep_alive,
        }
        try:
            r = await self._client.post("/api/chat", json=payload)
            r.raise_for_status()
            return r.json()
        except httpx.HTTPError as exc:
            raise OllamaError(f"chat failed: {exc}") from exc

    # ── model management ─────────────────────────────────────────

    async def pull(self, model: str) -> AsyncIterator[dict]:
        """Download a model, yielding progress status dicts from Ollama."""
        payload = {"name": model, "stream": True}
        try:
            async with self._client.stream(
                "POST", "/api/pull", json=payload, timeout=None
            ) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    if line.strip():
                        yield json.loads(line)
        except httpx.HTTPError as exc:
            raise OllamaError(f"pull failed: {exc}") from exc
