"""Logging configuration.

Supports two output modes selected by ``LOG_JSON``:

* **text** (default, dev) — human-readable single line per record.
* **json** (prod) — structured records suitable for log shippers.

A request-id is attached to every log record via a contextvar so that all
logs emitted while handling a single request can be correlated.
"""

from __future__ import annotations

import contextvars
import json
import logging
import sys
from datetime import datetime, timezone
from typing import Any

from app.config import LogLevel, Settings

# Correlation id for the current request; set by RequestContextMiddleware.
request_id_ctx: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "request_id", default=None
)


class RequestIdFilter(logging.Filter):
    """Inject the current request id (if any) onto every record."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_ctx.get()
        return True


class JsonFormatter(logging.Formatter):
    """Render log records as compact JSON."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        if rid := getattr(record, "request_id", None):
            payload["request_id"] = rid
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        # Merge any structured `extra` fields.
        for key, value in record.__dict__.items():
            if key not in _RESERVED and not key.startswith("_"):
                payload.setdefault(key, value)
        return json.dumps(payload, default=str)


class TextFormatter(logging.Formatter):
    """Human-friendly formatter that appends the request id when present."""

    default_fmt = "%(asctime)s %(levelname)-7s [%(name)s] %(message)s"

    def __init__(self) -> None:
        super().__init__(self.default_fmt, datefmt="%H:%M:%S")

    def format(self, record: logging.LogRecord) -> str:
        base = super().format(record)
        if rid := getattr(record, "request_id", None):
            base = f"{base} (req={rid})"
        return base


_RESERVED = set(logging.LogRecord("", 0, "", 0, "", (), None).__dict__) | {
    "request_id",
    "message",
    "asctime",
}


def configure_logging(settings: Settings) -> None:
    """Install handlers/formatters on the root logger. Idempotent."""
    level = getattr(logging, LogLevel(settings.log_level).value)

    handler = logging.StreamHandler(sys.stdout)
    handler.addFilter(RequestIdFilter())
    handler.setFormatter(JsonFormatter() if settings.log_json else TextFormatter())

    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(level)

    # Tame noisy third-party loggers; align uvicorn with our handler.
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        lg = logging.getLogger(name)
        lg.handlers.clear()
        lg.propagate = True
    logging.getLogger("sqlalchemy.engine").setLevel(
        logging.INFO if settings.db_echo else logging.WARNING
    )


def get_logger(name: str) -> logging.Logger:
    """Return a module logger."""
    return logging.getLogger(name)
