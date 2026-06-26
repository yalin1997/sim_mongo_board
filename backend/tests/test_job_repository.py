"""Repository tests against an in-memory MongoDB."""
from __future__ import annotations

import pytest

from tests.conftest import make_job


async def _seed(collection, docs):
    await collection.insert_many(docs)


async def test_find_all_paginates(job_repo, jobs_collection):
    await _seed(
        jobs_collection,
        [make_job(f"job-{i}", status="open") for i in range(5)],
    )
    page = await job_repo.find_all(skip=0, limit=2, sort=[("job_id", 1)])
    assert len(page) == 2
    assert page[0]["job_id"] == "job-0"


async def test_get_by_job_id(job_repo, jobs_collection):
    await _seed(jobs_collection, [make_job("abc", status="open")])
    assert (await job_repo.get_by_job_id("abc"))["status"] == "open"
    assert await job_repo.get_by_job_id("missing") is None


async def test_update_bumps_version_on_match(job_repo, jobs_collection):
    await _seed(jobs_collection, [make_job("abc", version=0, status="open")])
    updated = await job_repo.update("abc", {"status": "done"}, expected_version=0)
    assert updated is not None
    assert updated["status"] == "done"
    assert updated["_version"] == 1


async def test_update_returns_none_on_version_mismatch(job_repo, jobs_collection):
    await _seed(jobs_collection, [make_job("abc", version=2, status="open")])
    assert await job_repo.update("abc", {"status": "done"}, expected_version=0) is None
    # the document must be untouched
    doc = await job_repo.get_by_job_id("abc")
    assert doc["status"] == "open"
    assert doc["_version"] == 2


async def test_search_executes_filter(job_repo, jobs_collection):
    await _seed(
        jobs_collection,
        [make_job("a", owner="alice"), make_job("b", owner="bob")],
    )
    results = await job_repo.search({"owner": {"$regex": "ali", "$options": "i"}})
    assert [r["job_id"] for r in results] == ["a"]


async def test_count_filtered(job_repo, jobs_collection):
    await _seed(
        jobs_collection,
        [make_job("a", status="open"), make_job("b", status="open"), make_job("c", status="done")],
    )
    assert await job_repo.count({"status": "open"}) == 2


async def test_sample_schema_collects_nested_and_sparse_keys(job_repo, jobs_collection):
    await _seed(
        jobs_collection,
        [
            make_job("a", status="open", meta={"region": "us"}),
            make_job("b", priority="high"),  # key only present on a later doc
        ],
    )
    keys = await job_repo.sample_schema(sample_size=50, max_depth=2)
    assert {"job_id", "status", "priority", "meta", "meta.region"} <= keys
    assert "_id" not in keys
