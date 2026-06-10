"""System endpoint schemas: health and version."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

Status = Literal["ok", "degraded", "down"]


class SubsystemHealth(BaseModel):
    name: str
    status: Status
    detail: str | None = None


class HealthResponse(BaseModel):
    status: Status
    subsystems: list[SubsystemHealth]


class VersionResponse(BaseModel):
    app: str
    api: str
    schema_revision: str | None = None
    engine: str | None = None
    model: str | None = None
