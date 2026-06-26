"""JobRepository — raw MongoDB operations for the jobs collection.

The repository is intentionally thin: it executes queries that have already
been built (and sanitised) by the service layer. Collection injection makes it
trivial to unit-test against an in-memory mock.
"""
from __future__ import annotations

from typing import Any

from motor.motor_asyncio import AsyncIOMotorCollection
from pymongo import ReturnDocument

from app.repositories.schema_utils import collect_schema


class JobRepository:
    """CRUD + search over the jobs collection."""

    def __init__(self, collection: AsyncIOMotorCollection):
        self._collection = collection

    async def find_all(
        self,
        skip: int = 0,
        limit: int = 20,
        sort: list[tuple[str, int]] | None = None,
    ) -> list[dict[str, Any]]:
        cursor = self._collection.find({})
        if sort:
            cursor = cursor.sort(sort)
        cursor = cursor.skip(skip).limit(limit)
        return await cursor.to_list(length=limit)

    async def search(
        self, filter: dict[str, Any], skip: int = 0, limit: int = 20
    ) -> list[dict[str, Any]]:
        """Execute a pre-built (already escaped) filter."""
        cursor = self._collection.find(filter).skip(skip).limit(limit)
        return await cursor.to_list(length=limit)

    async def get_by_job_id(self, job_id: str) -> dict[str, Any] | None:
        return await self._collection.find_one({"job_id": job_id})

    async def update(
        self, job_id: str, patch: dict[str, Any], expected_version: int
    ) -> dict[str, Any] | None:
        """Optimistic-concurrency update.

        Only updates the doc whose ``_version`` still matches
        ``expected_version``; bumps ``_version`` atomically. Returns the updated
        document, or ``None`` when the version no longer matches (stale read).
        """
        return await self._collection.find_one_and_update(
            {"job_id": job_id, "_version": expected_version},
            {"$set": patch, "$inc": {"_version": 1}},
            return_document=ReturnDocument.AFTER,
        )

    async def count(self, filter: dict[str, Any] | None = None, *, estimated: bool = False) -> int:
        """Count documents.

        For the unfiltered list we use the fast ``estimated_document_count``;
        for filtered searches we use a real ``count_documents``.
        """
        if estimated and not filter:
            return await self._collection.estimated_document_count()
        return await self._collection.count_documents(filter or {})

    async def exists(self, job_id: str) -> bool:
        return (await self._collection.find_one({"job_id": job_id})) is not None

    async def sample_schema(self, sample_size: int, max_depth: int) -> set[str]:
        """Sample random documents and return the union of their flattened keys.

        Uses ``$sample`` (random) rather than the first N documents to reduce the
        chance of missing keys that only appear in later-inserted jobs.
        """
        docs: list[dict[str, Any]]
        try:
            cursor = self._collection.aggregate([{"$sample": {"size": sample_size}}])
            docs = await cursor.to_list(length=sample_size)
        except Exception:
            # Some engines/mocks lack $sample — fall back to a plain scan.
            cursor = self._collection.find({}).limit(sample_size)
            docs = await cursor.to_list(length=sample_size)
        return collect_schema(docs, max_depth)
