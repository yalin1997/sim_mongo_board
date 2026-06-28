"""Shared test fixtures (in-memory MongoDB via mongomock-motor)."""
from __future__ import annotations

from contextlib import asynccontextmanager

import bcrypt
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from mongomock_motor import AsyncMongoMockClient

from app.core.config import Settings
from app.core.database import MongoDBConnection
from app.main import create_app
from app.repositories.audit_repository import AuditRepository
from app.repositories.job_repository import JobRepository
from app.services.audit_service import AuditService
from app.services.job_service import JobService

# Shared credential used by the fallback-auth fixtures.
TEST_PASSWORD = "correct-horse-battery-staple"


def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode(), bcrypt.gensalt()).decode()


class FakeConnection(MongoDBConnection):
    """A MongoDBConnection backed by an in-memory mongomock client."""

    def __init__(self, settings: Settings, client: AsyncMongoMockClient):
        super().__init__(settings)
        self._client = client

    async def connect(self) -> None:  # no real network
        return None

    async def ping(self) -> bool:
        return True


@pytest.fixture
def settings() -> Settings:
    return Settings(
        read_only=False,
        schema_sample_size=50,
        schema_max_depth=2,
        max_page_size=100,
        db_name="jobs_test",
        collection_name="jobs",
        audit_collection_name="job_audit",
    )


@pytest.fixture
def mongo_client() -> AsyncMongoMockClient:
    return AsyncMongoMockClient()


@pytest.fixture
def db(mongo_client, settings):
    return mongo_client[settings.db_name]


@pytest.fixture
def jobs_collection(db, settings):
    return db[settings.collection_name]


@pytest.fixture
def audit_collection(db, settings):
    return db[settings.audit_collection_name]


@pytest.fixture
def job_repo(jobs_collection) -> JobRepository:
    return JobRepository(jobs_collection)


@pytest.fixture
def audit_service(audit_collection) -> AuditService:
    return AuditService(AuditRepository(audit_collection))


@pytest.fixture
def job_service(job_repo, audit_service, settings) -> JobService:
    return JobService(job_repo, audit_service, settings)


def make_job(job_id: str, version: int = 0, **fields) -> dict:
    return {"job_id": job_id, "_version": version, **fields}


@pytest.fixture
def fallback_settings() -> Settings:
    """Settings with password fallback enabled and a known admin credential."""
    return Settings(
        read_only=False,
        schema_sample_size=50,
        schema_max_depth=2,
        max_page_size=100,
        db_name="jobs_test",
        collection_name="jobs",
        audit_collection_name="job_audit",
        fallback_auth_enabled=True,
        admin_username="admin",
        admin_password_hash=hash_password(TEST_PASSWORD),
        jwt_secret="test-jwt-secret",
        jwt_ttl_hours=8,
        cookie_secure=False,  # so the http test client stores/sends the cookie
    )


@pytest.fixture(autouse=True)
def _reset_rate_limiter():
    """Clear the process-wide login rate limiter between tests (if present)."""
    try:
        from app.core.ratelimit import limiter
    except ImportError:
        yield
        return
    limiter.reset()
    yield
    limiter.reset()


@asynccontextmanager
async def client_for(settings: Settings):
    """Yield ``(http, connection)`` for an app built from ``settings``.

    No default headers are attached, so tests control exactly which of
    ``X-Actor`` / cookie are sent — used by the gate and auth suites.
    """
    connection = FakeConnection(settings, AsyncMongoMockClient())
    app = create_app(settings)
    app.state.mongo = connection
    app.state.settings = settings
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as http:
        yield http, connection


@pytest_asyncio.fixture
async def api(settings):
    """An httpx client wired to the app with an in-memory Mongo connection.

    Sends a default ``X-Actor`` header so the now-gated read routes don't 401;
    individual tests override it per-request where they assert on the actor.
    """
    client = AsyncMongoMockClient()
    connection = FakeConnection(settings, client)
    app = create_app(settings)
    app.state.mongo = connection
    app.state.settings = settings
    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
        headers={"X-Actor": "test-actor"},
    ) as http:
        yield http, connection, settings
