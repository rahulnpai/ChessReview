"""Coach (explanation) service.

High-level facade over the model manager + inference client. Builds prompts,
ensures the model is available, runs local inference, and caches results in
``generated_reports``. Supports both buffered (returns text) and streaming
(yields tokens) completion. Degrades gracefully: if Ollama or the model is
unavailable, generation raises 503 while the rest of the app keeps working.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from dataclasses import dataclass

from app.config import Settings, get_settings
from app.core.errors import ServiceUnavailableError
from app.core.logging import get_logger
from app.services.llm import store
from app.services.llm.client import OllamaClient, OllamaError
from app.services.llm.models import ModelManager

logger = get_logger(__name__)


@dataclass
class CoachResult:
    text: str
    model: str
    cached: bool
    tokens: int | None = None


class CoachService:
    def __init__(
        self,
        client: OllamaClient,
        manager: ModelManager,
        settings: Settings | None = None,
    ) -> None:
        self.client = client
        self.manager = manager
        self.settings = settings or get_settings()

    async def status(self) -> dict:
        return await self.manager.status()

    async def is_available(self) -> bool:
        return await self.client.is_reachable()

    def _options(self) -> dict:
        return {
            "temperature": self.settings.ollama_temperature,
            "num_ctx": self.settings.ollama_num_ctx,
        }

    async def _prepare(self, model: str | None) -> str:
        model = self.manager.resolve(model)
        if not await self.manager.ensure(model):
            raise ServiceUnavailableError(
                f"model '{model}' is not available locally "
                "(is Ollama running and the model pulled?)"
            )
        return model

    async def complete(
        self,
        *,
        kind: str,
        system: str,
        prompt: str,
        game_id: int | None = None,
        analysis_id: int | None = None,
        model: str | None = None,
        title: str | None = None,
        meta: dict | None = None,
        use_cache: bool = True,
    ) -> CoachResult:
        """Buffered completion with read-through cache."""
        model = await self._prepare(model)
        key = store.cache_key(model, system, prompt)

        if use_cache and game_id is not None:
            cached = await asyncio.to_thread(store.read_cached, game_id, kind, key)
            if cached is not None:
                return CoachResult(text=cached, model=model, cached=True)

        try:
            res = await self.client.generate(
                model, prompt, system, self._options(), self.settings.ollama_keep_alive
            )
        except OllamaError as exc:
            raise ServiceUnavailableError(str(exc)) from exc

        text = (res.get("response") or "").strip()
        tokens = res.get("eval_count")
        if use_cache and game_id is not None and text:
            await asyncio.to_thread(
                store.store, game_id, analysis_id, kind, key, model, title, text, tokens, meta
            )
        return CoachResult(text=text, model=model, cached=False, tokens=tokens)

    async def stream(
        self,
        *,
        kind: str,
        system: str,
        prompt: str,
        game_id: int | None = None,
        analysis_id: int | None = None,
        model: str | None = None,
        title: str | None = None,
        meta: dict | None = None,
        use_cache: bool = True,
    ) -> AsyncIterator[str]:
        """Streaming completion; caches the full text once the stream ends."""
        model = await self._prepare(model)
        key = store.cache_key(model, system, prompt)

        if use_cache and game_id is not None:
            cached = await asyncio.to_thread(store.read_cached, game_id, kind, key)
            if cached is not None:
                yield cached
                return

        chunks: list[str] = []
        try:
            async for chunk in self.client.stream_generate(
                model, prompt, system, self._options(), self.settings.ollama_keep_alive
            ):
                chunks.append(chunk)
                yield chunk
        except OllamaError as exc:
            raise ServiceUnavailableError(str(exc)) from exc

        text = "".join(chunks).strip()
        if use_cache and game_id is not None and text:
            await asyncio.to_thread(
                store.store, game_id, analysis_id, kind, key, model, title, text, None, meta
            )

    async def chat(
        self, message: str, system: str, history: list[dict] | None = None, model: str | None = None
    ) -> CoachResult:
        """Free-form Q&A (not cached)."""
        model = await self._prepare(model)
        messages = [{"role": "system", "content": system}]
        messages.extend(history or [])
        messages.append({"role": "user", "content": message})
        try:
            res = await self.client.chat(
                model, messages, self._options(), self.settings.ollama_keep_alive
            )
        except OllamaError as exc:
            raise ServiceUnavailableError(str(exc)) from exc
        text = (res.get("message", {}) or {}).get("content", "").strip()
        return CoachResult(text=text, model=model, cached=False, tokens=res.get("eval_count"))
