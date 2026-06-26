"""AuditService — record and query the job change history."""
from __future__ import annotations

from typing import Any

from app.models.audit import AuditLog
from app.repositories.audit_repository import AuditRepository


# Internal bookkeeping fields that are not meaningful in a change diff.
_DIFF_IGNORED = {"_id", "_version"}


def diff_keys(before: dict[str, Any], after: dict[str, Any]) -> list[str]:
    """Return the sorted set of business keys whose value changed."""
    changed: set[str] = set()
    for key in (set(before) | set(after)) - _DIFF_IGNORED:
        if before.get(key) != after.get(key):
            changed.add(key)
    return sorted(changed)


class AuditService:
    """Records every successful update and exposes a job's history."""

    def __init__(self, repository: AuditRepository):
        self._repository = repository

    async def record(
        self,
        *,
        job_id: str,
        actor: str,
        before: dict[str, Any],
        after: dict[str, Any],
        action: str = "update",
    ) -> AuditLog:
        entry = AuditLog(
            job_id=job_id,
            actor=actor,
            action=action,
            before=before,
            after=after,
            changed_keys=diff_keys(before, after),
        )
        await self._repository.insert(entry)
        return entry

    async def history(self, job_id: str, limit: int = 50) -> list[dict[str, Any]]:
        return await self._repository.history(job_id, limit)
