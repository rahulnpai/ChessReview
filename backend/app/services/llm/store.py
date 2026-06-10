"""Persistence/caching of LLM coaching output in ``generated_reports``.

Keyed by ``(game_id, kind, prompt_hash)`` where ``prompt_hash`` covers the
model + system + prompt, so identical requests reuse a stored generation
instead of re-invoking the model.
"""

from __future__ import annotations

import hashlib

from sqlalchemy import select

from app.core.db import session_scope
from app.models.generated_report import GeneratedReport


def cache_key(model: str, system: str, prompt: str) -> str:
    raw = f"{model}\x00{system}\x00{prompt}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def read_cached(game_id: int, kind: str, prompt_hash: str) -> str | None:
    with session_scope() as db:
        row = db.scalar(
            select(GeneratedReport).where(
                GeneratedReport.game_id == game_id,
                GeneratedReport.kind == kind,
                GeneratedReport.prompt_hash == prompt_hash,
            )
        )
        return row.content_md if row else None


def store(
    game_id: int,
    analysis_id: int | None,
    kind: str,
    prompt_hash: str,
    model: str,
    title: str | None,
    content: str,
    tokens: int | None = None,
    meta: dict | None = None,
) -> int:
    with session_scope() as db:
        # Idempotent on the unique (game_id, kind, prompt_hash).
        existing = db.scalar(
            select(GeneratedReport).where(
                GeneratedReport.game_id == game_id,
                GeneratedReport.kind == kind,
                GeneratedReport.prompt_hash == prompt_hash,
            )
        )
        if existing is not None:
            existing.content_md = content
            db.flush()
            return existing.id
        report = GeneratedReport(
            game_id=game_id,
            analysis_id=analysis_id,
            kind=kind,
            model=model,
            title=title,
            content_md=content,
            prompt_hash=prompt_hash,
            tokens=tokens,
            meta_json=meta,
        )
        db.add(report)
        db.flush()
        return report.id
