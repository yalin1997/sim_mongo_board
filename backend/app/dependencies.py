"""FastAPI dependency providers (composition root for the service graph)."""
from __future__ import annotations

from fastapi import Depends, Request

from app.core.config import Settings, get_settings
from app.core.database import MongoDBConnection
from app.repositories.audit_repository import AuditRepository
from app.repositories.job_repository import JobRepository
from app.services.audit_service import AuditService
from app.services.job_service import JobService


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


def get_actor(
    request: Request, settings: Settings = Depends(get_app_settings)
) -> str:
    """Resolve the acting user from the configured header (SSO proxy)."""
    return request.headers.get(settings.actor_header) or "unknown"
