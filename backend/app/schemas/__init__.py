"""Pydantic request/response schemas (the OpenAPI contract surface)."""

from app.schemas.common import ErrorResponse, Page, PageMeta
from app.schemas.system import HealthResponse, SubsystemHealth, VersionResponse

__all__ = [
    "ErrorResponse",
    "Page",
    "PageMeta",
    "HealthResponse",
    "SubsystemHealth",
    "VersionResponse",
]
