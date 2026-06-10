"""Model manager — the catalogue of supported local models + availability.

Default: Qwen3 8B. Also supported: Qwen3 14B, Llama 3.1 8B, Gemma 3. Any other
locally-installed Ollama tag can still be used (passthrough), but the catalogue
drives the UI and the ``ensure``/auto-pull behaviour.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.config import Settings, get_settings
from app.core.logging import get_logger
from app.services.llm.client import OllamaClient, OllamaError

logger = get_logger(__name__)


@dataclass(frozen=True)
class ModelSpec:
    tag: str          # Ollama tag, e.g. "qwen3:8b"
    label: str        # human-friendly name
    params: str       # parameter size
    context: int      # context window (tokens)
    notes: str = ""


# Catalogue of supported models. Order = display order.
SUPPORTED_MODELS: list[ModelSpec] = [
    ModelSpec("qwen3:8b", "Qwen3 8B", "8B", 32768, "Default — strong reasoning, fast"),
    ModelSpec("qwen3:14b", "Qwen3 14B", "14B", 32768, "Higher quality, slower"),
    ModelSpec("llama3.1:8b", "Llama 3.1 8B", "8B", 131072, "Long context"),
    ModelSpec("gemma3", "Gemma 3", "—", 8192, "Compact, efficient"),
]
_BY_TAG = {m.tag: m for m in SUPPORTED_MODELS}


class ModelManager:
    def __init__(self, client: OllamaClient, settings: Settings | None = None) -> None:
        self._client = client
        self._settings = settings or get_settings()

    @property
    def default_model(self) -> str:
        return self._settings.ollama_model

    def resolve(self, model: str | None) -> str:
        """Pick the tag to use (requested, else the configured default)."""
        return model or self.default_model

    def spec(self, tag: str) -> ModelSpec | None:
        return _BY_TAG.get(tag)

    async def installed(self) -> list[str]:
        return await self._client.list_models()

    async def ensure(self, model: str) -> bool:
        """Make sure ``model`` is available locally.

        Returns True if present (or successfully auto-pulled), False otherwise.
        Auto-pull only happens when ``OLLAMA_AUTO_PULL`` is enabled.
        """
        try:
            installed = await self._client.list_models()
        except OllamaError:
            return False
        if model in installed:
            return True
        if not self._settings.ollama_auto_pull:
            logger.warning("model %s not installed and auto-pull disabled", model)
            return False
        logger.info("auto-pulling model %s ...", model)
        try:
            async for status in self._client.pull(model):
                if status.get("error"):
                    logger.error("pull error for %s: %s", model, status["error"])
                    return False
        except OllamaError:
            return False
        return model in await self._client.list_models()

    async def status(self) -> dict:
        """Availability snapshot for the catalogue + the active default."""
        try:
            installed = set(await self._client.list_models())
            reachable = True
        except OllamaError:
            installed = set()
            reachable = False
        return {
            "available": reachable,
            "host": self._settings.ollama_host,
            "default_model": self.default_model,
            "default_installed": self.default_model in installed,
            "models": [
                {
                    "tag": m.tag,
                    "label": m.label,
                    "params": m.params,
                    "context": m.context,
                    "notes": m.notes,
                    "installed": m.tag in installed,
                    "default": m.tag == self.default_model,
                }
                for m in SUPPORTED_MODELS
            ],
        }
