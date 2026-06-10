"""Local LLM (Ollama) integration — model manager, inference, coaching.

Everything runs locally against an Ollama server (default
``http://localhost:11434``). No cloud APIs are used. Default model: Qwen3 8B,
with support for Qwen3 14B, Llama 3.1 8B, and Gemma 3.
"""

from app.services.llm.client import OllamaClient, OllamaError
from app.services.llm.coach import CoachResult, CoachService
from app.services.llm.models import SUPPORTED_MODELS, ModelManager, ModelSpec

__all__ = [
    "OllamaClient",
    "OllamaError",
    "ModelManager",
    "ModelSpec",
    "SUPPORTED_MODELS",
    "CoachService",
    "CoachResult",
]
