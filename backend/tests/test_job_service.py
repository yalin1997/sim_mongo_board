"""Service-layer tests: read-only, concurrency, audit, search building."""
from __future__ import annotations

import pytest

from app.core.errors import (
    ConflictError,
    NotFoundError,
    ReadOnlyError,
    ValidationError,
)
from tests.conftest import make_job


async def test_get_schema_pins_job_id_first(job_service, jobs_collection):
    await jobs_collection.insert_many(
        [make_job("a", status="open"), make_job("b", priority="high")]
    )
    schema = await job_service.get_schema(force=True)
    assert schema[0] == "job_id"
    assert {"status", "priority"} <= set(schema)


async def test_build_search_filter_escapes_regex(job_service, jobs_collection):
    await jobs_collection.insert_one(make_job("a", status="open"))
    filt = await job_service.build_search_filter(".*", field="status")
    assert filt["status"]["$regex"] == r"\.\*"


async def test_build_search_filter_all_fields_is_or(job_service, jobs_collection):
    await jobs_collection.insert_one(make_job("a", status="open", owner="x"))
    filt = await job_service.build_search_filter("foo", field="all")
    assert "$or" in filt


async def test_build_search_filter_rejects_empty(job_service):
    with pytest.raises(ValidationError):
        await job_service.build_search_filter("   ", field="all")


async def test_build_search_filter_rejects_unknown_field(job_service, jobs_collection):
    await jobs_collection.insert_one(make_job("a", status="open"))
    with pytest.raises(ValidationError):
        await job_service.build_search_filter("foo", field="nonexistent")


async def test_search_clamps_page_size(job_service, jobs_collection):
    await jobs_collection.insert_one(make_job("a", status="open"))
    result = await job_service.search_jobs("open", "all", page=1, page_size=9999)
    assert result["page_size"] == 100  # MAX_PAGE_SIZE from settings


async def test_update_blocked_when_read_only(job_service, jobs_collection, settings):
    settings.read_only = True
    await jobs_collection.insert_one(make_job("a", status="open"))
    with pytest.raises(ReadOnlyError):
        await job_service.update_job("a", {"status": "done"}, 0, actor="ops")


async def test_update_unknown_job_raises_not_found(job_service, jobs_collection):
    # Seed a real job so "status" is a known schema key; then target a ghost id.
    await jobs_collection.insert_one(make_job("real", status="open"))
    with pytest.raises(NotFoundError):
        await job_service.update_job("ghost", {"status": "x"}, 0, actor="ops")


async def test_update_version_mismatch_raises_conflict(job_service, jobs_collection):
    await jobs_collection.insert_one(make_job("a", version=3, status="open"))
    with pytest.raises(ConflictError):
        await job_service.update_job("a", {"status": "done"}, 0, actor="ops")


async def test_update_rejects_operator_keys(job_service, jobs_collection):
    await jobs_collection.insert_one(make_job("a", version=0, status="open"))
    with pytest.raises(ValidationError):
        await job_service.update_job("a", {"$where": "1"}, 0, actor="ops")


async def test_update_rejects_unknown_key(job_service, jobs_collection):
    await jobs_collection.insert_one(make_job("a", version=0, status="open"))
    with pytest.raises(ValidationError):
        await job_service.update_job("a", {"unknown": "x"}, 0, actor="ops")


async def test_update_success_increments_version_and_audits(
    job_service, jobs_collection, audit_collection
):
    await jobs_collection.insert_one(make_job("a", version=0, status="open"))
    result = await job_service.update_job(
        "a", {"status": "done"}, 0, actor="alice"
    )
    assert result["status"] == "done"
    assert result["_version"] == 1

    history = await job_service.get_history("a")
    assert len(history) == 1
    entry = history[0]
    assert entry["actor"] == "alice"
    assert entry["changed_keys"] == ["status"]
    assert entry["before"]["status"] == "open"
    assert entry["after"]["status"] == "done"


async def test_update_strips_forbidden_keys(job_service, jobs_collection):
    await jobs_collection.insert_one(make_job("a", version=0, status="open"))
    # job_id is forbidden; after stripping only status remains -> succeeds
    result = await job_service.update_job(
        "a", {"status": "done", "job_id": "hacked"}, 0, actor="ops"
    )
    assert result["job_id"] == "a"
    assert result["status"] == "done"


async def test_update_empty_patch_after_strip_raises(job_service, jobs_collection):
    await jobs_collection.insert_one(make_job("a", version=0, status="open"))
    with pytest.raises(ValidationError):
        await job_service.update_job("a", {"_version": 5}, 0, actor="ops")
