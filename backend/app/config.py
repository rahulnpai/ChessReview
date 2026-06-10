"""Centralised, environment-driven settings.

All runtime configuration flows through :class:`Settings`, loaded once and
cached via :func:`get_settings`. Nothing else in the codebase should read
``os.environ`` directly — inject settings instead so behaviour stays testable.
"""

from __future__ import annotations

from enum import Enum
from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import Field, computed_field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class AppEnv(str, Enum):
    development = "development"
    production = "production"
    test = "test"


class LogLevel(str, Enum):
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"


class Settings(BaseSettings):
    """Process-wide configuration sourced from environment / ``.env``."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Application ──────────────────────────────────────────────
    app_name: str = "Chess Analysis Platform"
    app_env: AppEnv = AppEnv.development
    debug: bool = True
    api_v1_prefix: str = "/api/v1"

    # ── Logging ──────────────────────────────────────────────────
    log_level: LogLevel = LogLevel.INFO
    log_json: bool = False

    # ── HTTP server ──────────────────────────────────────────────
    host: str = "0.0.0.0"
    port: int = 8000
    # NoDecode stops pydantic-settings from JSON-decoding the env value, so a
    # plain comma-separated string (e.g. "http://a,http://b") reaches the
    # validator below instead of raising a SettingsError.
    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:3000"]
    )

    # ── Database ─────────────────────────────────────────────────
    db_path: Path = Path("./data/app.db")
    db_echo: bool = False

    # ── Engine (Stockfish 17 NNUE) ───────────────────────────────
    engine_binary_path: str = "stockfish"
    engine_nnue_path: Path | None = None  # external .nnue; None => use embedded net
    engine_default_depth: int = 18
    engine_default_multipv: int = 3
    engine_default_threads: int = 1
    engine_hash_mb: int = 128
    engine_pool_size: int = 2
    engine_start_timeout: float = 15.0  # seconds for the UCI handshake
    engine_go_timeout: float = 180.0  # seconds for a single search

    # ── Analysis queue ───────────────────────────────────────────
    analysis_workers: int = 1  # concurrent games analysed at once
    analysis_flush_every: int = 8  # persist + emit progress every N plies

    # ── Ollama (local LLM, no cloud) ─────────────────────────────
    ollama_host: str = "http://localhost:11434"
    ollama_model: str = "qwen3:8b"  # default coaching model
    ollama_request_timeout: float = 120.0
    ollama_keep_alive: str = "5m"  # how long Ollama keeps the model loaded
    ollama_num_ctx: int = 8192
    ollama_temperature: float = 0.4
    ollama_auto_pull: bool = False  # pull missing models on demand

    @field_validator("engine_nnue_path", mode="before")
    @classmethod
    def _blank_path_to_none(cls, v: object) -> object:
        """Treat an empty/blank env value as 'use the embedded NNUE net'.

        Without this, ``ENGINE_NNUE_PATH=`` parses to ``Path('.')`` and we would
        wrongly point Stockfish's ``EvalFile`` at the current directory, which
        breaks evaluation (searches hang).
        """
        if isinstance(v, str) and not v.strip():
            return None
        return v

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_cors(cls, v: object) -> object:
        """Accept a comma-separated string from the environment."""
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(",") if origin.strip()]
        return v

    @computed_field  # type: ignore[prop-decorator]
    @property
    def database_url(self) -> str:
        """SQLAlchemy URL for the SQLite database (sync driver)."""
        return f"sqlite:///{self.db_path}"

    @computed_field  # type: ignore[prop-decorator]
    @property
    def is_production(self) -> bool:
        return self.app_env is AppEnv.production


@lru_cache
def get_settings() -> Settings:
    """Return the cached singleton settings instance."""
    return Settings()
