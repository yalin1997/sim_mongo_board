"""Application error hierarchy and FastAPI exception handlers.

Every handled error is rendered to a consistent JSON body:

    { "error": { "code", "message", "request_id" } }
"""
from __future__ import annotations

import logging

from fastapi import FastAPI, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

logger = logging.getLogger("app.errors")


class AppError(Exception):
    """Base class for all application errors."""

    status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR
    code: str = "internal_error"

    def __init__(self, message: str | None = None):
        self.message = message or self.__class__.__doc__ or "Internal error"
        super().__init__(self.message)


class NotFoundError(AppError):
    """The requested resource was not found."""

    status_code = status.HTTP_404_NOT_FOUND
    code = "not_found"


class UnauthorizedError(AppError):
    """Authentication is required and was missing or invalid."""

    status_code = status.HTTP_401_UNAUTHORIZED
    code = "unauthorized"


class RateLimitedError(AppError):
    """Too many requests; the client is being rate limited."""

    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    code = "rate_limited"


class ConflictError(AppError):
    """The resource was modified concurrently (optimistic-lock conflict)."""

    status_code = status.HTTP_409_CONFLICT
    code = "conflict"


class ValidationError(AppError):
    """The request payload failed validation."""

    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
    code = "validation_error"


class ReadOnlyError(AppError):
    """Writes are disabled because the service is in read-only mode."""

    status_code = status.HTTP_403_FORBIDDEN
    code = "read_only"


class DatabaseUnavailableError(AppError):
    """The database is unreachable."""

    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    code = "database_unavailable"


def _error_body(code: str, message: str, request_id: str) -> dict:
    return {"error": {"code": code, "message": message, "request_id": request_id}}


def _request_id(request: Request) -> str:
    return getattr(request.state, "request_id", "-")


def register_exception_handlers(app: FastAPI) -> None:
    """Attach the consistent exception handlers to a FastAPI app."""

    @app.exception_handler(AppError)
    async def _handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        rid = _request_id(request)
        logger.warning(
            "app_error",
            extra={"code": exc.code, "error_message": exc.message, "request_id": rid},
        )
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_body(exc.code, exc.message, rid),
            headers={"X-Request-ID": rid},
        )

    @app.exception_handler(RequestValidationError)
    async def _handle_validation(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        rid = _request_id(request)
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=_error_body(
                "validation_error", "Request validation failed", rid
            )
            | {"detail": jsonable_encoder(exc.errors())},
            headers={"X-Request-ID": rid},
        )

    @app.exception_handler(Exception)
    async def _handle_unexpected(request: Request, exc: Exception) -> JSONResponse:
        rid = _request_id(request)
        logger.exception("unhandled_error", extra={"request_id": rid})
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_error_body("internal_error", "Internal server error", rid),
            headers={"X-Request-ID": rid},
        )
