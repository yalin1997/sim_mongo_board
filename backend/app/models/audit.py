"""Audit-log domain model."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class AuditLog(BaseModel):
    """An append-only record of a single job change."""

    job_id: str
    actor: str
    action: str = "update"
    before: dict[str, Any] = Field(default_factory=dict)
    after: dict[str, Any] = Field(default_factory=dict)
    changed_keys: list[str] = Field(default_factory=list)
    ts: datetime = Field(default_factory=_utcnow)

    def to_mongo(self) -> dict[str, Any]:
        return self.model_dump()
