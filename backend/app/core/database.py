"""MongoDB connection singleton (Motor) + index management."""
from __future__ import annotations

import logging

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorCollection
from pymongo import ASCENDING, TEXT
from pymongo.errors import PyMongoError

from app.core.config import Settings
from app.core.errors import DatabaseUnavailableError

logger = logging.getLogger("app.database")


class MongoDBConnection:
    """Holds a single Motor client for the application's lifetime."""

    def __init__(self, settings: Settings):
        self._settings = settings
        self._client: AsyncIOMotorClient | None = None

    @property
    def client(self) -> AsyncIOMotorClient:
        if self._client is None:
            raise DatabaseUnavailableError("MongoDB client is not connected")
        return self._client

    async def connect(self) -> None:
        """Open the Motor client and ensure indexes once at startup."""
        if self._client is not None:
            return
        self._client = AsyncIOMotorClient(
            self._settings.mongodb_uri,
            maxPoolSize=self._settings.mongo_max_pool_size,
            serverSelectionTimeoutMS=self._settings.mongo_server_selection_timeout_ms,
            connectTimeoutMS=self._settings.mongo_connect_timeout_ms,
        )
        logger.info("mongo_connected", extra={"db": self._settings.db_name})
        try:
            await self.ensure_indexes()
        except PyMongoError as exc:  # pragma: no cover - depends on live DB
            logger.warning("ensure_indexes_failed", extra={"error": str(exc)})

    async def disconnect(self) -> None:
        if self._client is not None:
            self._client.close()
            self._client = None
            logger.info("mongo_disconnected")

    def get_database(self):
        return self.client[self._settings.db_name]

    def get_collection(self, name: str) -> AsyncIOMotorCollection:
        return self.get_database()[name]

    async def ping(self) -> bool:
        """Return True if the server answers a ``ping`` command."""
        try:
            await self.client.admin.command("ping")
            return True
        except PyMongoError as exc:
            logger.warning("mongo_ping_failed", extra={"error": str(exc)})
            return False

    async def ensure_indexes(self) -> None:
        """Create the indexes the application relies on (idempotent)."""
        jobs = self.get_collection(self._settings.collection_name)
        await jobs.create_index(
            [("job_id", ASCENDING)], unique=True, name="uniq_job_id"
        )
        if self._settings.enable_text_index:
            await jobs.create_index([("$**", TEXT)], name="job_text")

        audit = self.get_collection(self._settings.audit_collection_name)
        await audit.create_index(
            [("job_id", ASCENDING), ("ts", ASCENDING)], name="audit_job_ts"
        )
        logger.info("indexes_ensured")
