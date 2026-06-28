"""FastAPI dependency providers (composition root for the service graph)."""
from __future__ import annotations

from fastapi import Depends, Request

from app.core.config import Settings, get_settings
from app.core.database import MongoDBConnection
from app.core.errors import UnauthorizedError
from app.core.jwt import decode_token
from app.repositories.audit_repository import AuditRepository
from app.repositories.job_repository import JobRepository
from app.services.audit_service import AuditService
from app.services.job_service import JobService

COOKIE_NAME = "job_board_token"


def get_connection(request: Request) -> MongoDBConnection:
    """Return the app-wide Mongo connection stored on app state."""
    return request.app.state.mongo


def get_app_settings(request: Request) -> Settings:
    """Return the settings the app was created with (falls back to cached)."""
    return getattr(request.app.state, "settings", None) or get_settings()


def get_job_service(
    connection: MongoDBConnection = Depends(get_connection),
    settings: Settings = Depends(get_app_settings),
) -> JobService:
    job_repo = JobRepository(connection.get_collection(settings.collection_name))
    audit_repo = AuditRepository(
        connection.get_collection(settings.audit_collection_name)
    )
    audit_service = AuditService(audit_repo)
    return JobService(job_repo, audit_service, settings)


def resolve_actor(
    request: Request, settings: Settings = Depends(get_app_settings)
) -> str:
    """Resolve the acting user, gating the request when it cannot be identified.

    Resolution order:
      1. ``X-Actor`` header (SSO proxy) — always trusted.
      2. ``job_board_token`` cookie — only when ``FALLBACK_AUTH_ENABLED=true``.
      3. Otherwise → ``401 Unauthorized``.

    Attached to the ``jobs`` router so every read and write route is gated.
    """
    header_actor = request.headers.get(settings.actor_header)
    if header_actor:
        return header_actor

    if settings.fallback_auth_enabled:
        token = request.cookies.get(COOKIE_NAME)
        if token:
            try:
                payload = decode_token(token, settings.jwt_secret)
            except UnauthorizedError:
                payload = None
            if payload and payload.get("sub"):
                return payload["sub"]

    raise UnauthorizedError("Authentication required")
