"""Pydantic request/response models for jobs."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class JobListResponse(BaseModel):
    """A page of jobs plus pagination metadata."""

    items: list[dict[str, Any]]
    page: int
    page_size: int
    total: int
    estimated: bool = False


class SchemaResponse(BaseModel):
    """The dynamically derived list of schema keys."""

    keys: list[str]
    sample_size: int


class UpdateJobRequest(BaseModel):
    """A partial update with the version the client last observed."""

    patch: dict[str, Any] = Field(..., description="Fields to update")
    expected_version: int = Field(
        ..., ge=0, description="The _version the client read before editing"
    )


class AuditEntryResponse(BaseModel):
    job_id: str
    actor: str
    action: str
    changed_keys: list[str]
    before: dict[str, Any]
    after: dict[str, Any]
    ts: str
