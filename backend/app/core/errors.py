"""Application exception types and FastAPI exception handlers.

All errors are rendered as a consistent problem-details body
(:class:`app.schemas.common.ErrorResponse`) and tagged with the current
request id for correlation with logs.
"""

from __future__ import annotations

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.logging import get_logger, request_id_ctx
from app.schemas.common import ErrorResponse

logger = get_logger(__name__)


class AppError(Exception):
    """Base class for expected, handled application errors."""

    status_code: int = status.HTTP_400_BAD_REQUEST
    title: str = "Application error"
    type_: str = "about:blank"

    def __init__(self, detail: str | None = None) -> None:
        self.detail = detail
        super().__init__(detail or self.title)


class NotFoundError(AppError):
    status_code = status.HTTP_404_NOT_FOUND
    title = "Resource not found"
    type_ = "not-found"


class ConflictError(AppError):
    status_code = status.HTTP_409_CONFLICT
    title = "Conflict"
    type_ = "conflict"


class ValidationAppError(AppError):
    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
    title = "Validation error"
    type_ = "validation-error"


class ServiceUnavailableError(AppError):
    """A dependency (engine, model) is unavailable; feature is degraded."""

    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    title = "Service unavailable"
    type_ = "service-unavailable"


def _render(status_code: int, title: str, type_: str, detail: str | None) -> JSONResponse:
    body = ErrorResponse(
        type=type_,
        title=title,
        status=status_code,
        detail=detail,
        request_id=request_id_ctx.get(),
    )
    return JSONResponse(status_code=status_code, content=body.model_dump())


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError) -> JSONResponse:
        logger.info("app error: %s (%s)", exc.title, exc.detail)
        return _render(exc.status_code, exc.title, exc.type_, exc.detail)

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        return _render(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "Validation error",
            "validation-error",
            str(exc.errors()),
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        return _render(exc.status_code, "HTTP error", "http-error", str(exc.detail))

    @app.exception_handler(Exception)
    async def _unhandled(_: Request, exc: Exception) -> JSONResponse:
        logger.exception("unhandled error: %s", exc)
        return _render(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            "Internal server error",
            "internal-error",
            None,  # never leak internals to clients
        )
