"""Shared schema primitives: errors and pagination envelopes."""

from __future__ import annotations

from typing import Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class ErrorResponse(BaseModel):
    """RFC7807-style problem details body."""

    type: str = Field(default="about:blank", description="Error type URI/slug")
    title: str = Field(description="Short, human-readable summary")
    status: int = Field(description="HTTP status code")
    detail: str | None = Field(default=None, description="Explanation for this occurrence")
    request_id: str | None = Field(default=None)


class PageMeta(BaseModel):
    total: int
    limit: int
    offset: int


class Page(BaseModel, Generic[T]):
    """Generic paginated collection envelope."""

    items: list[T]
    meta: PageMeta
