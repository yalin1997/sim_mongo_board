"""AuditRepository — append-only change log for jobs."""
from __future__ import annotations

from typing import Any

from motor.motor_asyncio import AsyncIOMotorCollection

from app.models.audit import AuditLog


class AuditRepository:
    """Writes and reads the append-only ``job_audit`` collection."""

    def __init__(self, collection: AsyncIOMotorCollection):
        self._collection = collection

    async def insert(self, entry: AuditLog) -> None:
        await self._collection.insert_one(entry.to_mongo())

    async def history(self, job_id: str, limit: int = 50) -> list[dict[str, Any]]:
        cursor = (
            self._collection.find({"job_id": job_id})
            .sort([("ts", -1)])
            .limit(limit)
        )
        return await cursor.to_list(length=limit)
