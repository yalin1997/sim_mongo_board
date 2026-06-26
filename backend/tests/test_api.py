"""Integration tests over the ASGI app (httpx)."""
from __future__ import annotations

import pytest

from tests.conftest import make_job


async def _seed(connection, settings, docs):
    coll = connection.get_collection(settings.collection_name)
    await coll.insert_many(docs)


async def test_health_live(api):
    http, _, _ = api
    resp = await http.get("/api/health/live")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


async def test_health_ready(api):
    http, _, _ = api
    resp = await http.get("/api/health/ready")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


async def test_request_id_header_present(api):
    http, _, _ = api
    resp = await http.get("/api/health/live")
    assert resp.headers.get("X-Request-ID")


async def test_schema_endpoint(api):
    http, conn, settings = api
    await _seed(conn, settings, [make_job("a", status="open", owner="x")])
    resp = await http.get("/api/schema")
    assert resp.status_code == 200
    keys = resp.json()["keys"]
    assert keys[0] == "job_id"
    assert "status" in keys


async def test_list_jobs_pagination(api):
    http, conn, settings = api
    await _seed(conn, settings, [make_job(f"job-{i}") for i in range(3)])
    resp = await http.get("/api/jobs?page=1&page_size=2")
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["items"]) == 2
    assert body["page_size"] == 2


async def test_get_job_found(api):
    http, conn, settings = api
    await _seed(conn, settings, [make_job("abc", status="open")])
    resp = await http.get("/api/jobs/abc")
    assert resp.status_code == 200
    assert resp.json()["job_id"] == "abc"


async def test_get_unknown_job_404(api):
    http, _, _ = api
    resp = await http.get("/api/jobs/ghost")
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "not_found"


async def test_search_treats_regex_literally(api):
    http, conn, settings = api
    await _seed(
        conn,
        settings,
        [make_job("a", status="open"), make_job("b", status=".*")],
    )
    resp = await http.get("/api/jobs/search?q=.*&field=status")
    assert resp.status_code == 200
    items = resp.json()["items"]
    # only the literal ".*" doc should match, not every doc
    assert [i["job_id"] for i in items] == ["b"]


async def test_update_success(api):
    http, conn, settings = api
    await _seed(conn, settings, [make_job("a", version=0, status="open")])
    resp = await http.put(
        "/api/jobs/a",
        json={"patch": {"status": "done"}, "expected_version": 0},
        headers={"X-Actor": "alice"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "done"
    assert body["_version"] == 1


async def test_update_stale_version_409(api):
    http, conn, settings = api
    await _seed(conn, settings, [make_job("a", version=3, status="open")])
    resp = await http.put(
        "/api/jobs/a",
        json={"patch": {"status": "done"}, "expected_version": 0},
    )
    assert resp.status_code == 409
    assert resp.json()["error"]["code"] == "conflict"


async def test_update_bad_patch_422(api):
    http, conn, settings = api
    await _seed(conn, settings, [make_job("a", version=0, status="open")])
    resp = await http.put(
        "/api/jobs/a",
        json={"patch": {"$where": "1"}, "expected_version": 0},
    )
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "validation_error"


async def test_update_read_only_403(api):
    http, conn, settings = api
    settings.read_only = True
    await _seed(conn, settings, [make_job("a", version=0, status="open")])
    resp = await http.put(
        "/api/jobs/a",
        json={"patch": {"status": "done"}, "expected_version": 0},
    )
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "read_only"


async def test_audit_history_endpoint(api):
    http, conn, settings = api
    await _seed(conn, settings, [make_job("a", version=0, status="open")])
    await http.put(
        "/api/jobs/a",
        json={"patch": {"status": "done"}, "expected_version": 0},
        headers={"X-Actor": "bob"},
    )
    resp = await http.get("/api/jobs/a/audit")
    assert resp.status_code == 200
    history = resp.json()
    assert len(history) == 1
    assert history[0]["actor"] == "bob"
    assert history[0]["changed_keys"] == ["status"]


# ------------------------------------------------------------------ /api/jobs/filter

async def test_filter_equality(api):
    http, conn, settings = api
    await _seed(
        conn,
        settings,
        [make_job("a", status="active"), make_job("b", status="closed")],
    )
    resp = await http.post("/api/jobs/filter", json={"filter": {"status": "active"}})
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["items"]) == 1
    assert body["items"][0]["job_id"] == "a"
    assert body["estimated"] is False


async def test_filter_or_operator(api):
    http, conn, settings = api
    await _seed(
        conn,
        settings,
        [
            make_job("a", status="active"),
            make_job("b", status="pending"),
            make_job("c", status="closed"),
        ],
    )
    resp = await http.post(
        "/api/jobs/filter",
        json={"filter": {"$or": [{"status": "active"}, {"status": "pending"}]}},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert {i["job_id"] for i in body["items"]} == {"a", "b"}


async def test_filter_comparison_operator(api):
    http, conn, settings = api
    await _seed(
        conn,
        settings,
        [make_job("a", count=1), make_job("b", count=5), make_job("c", count=10)],
    )
    resp = await http.post(
        "/api/jobs/filter", json={"filter": {"count": {"$gte": 5}}}
    )
    assert resp.status_code == 200
    body = resp.json()
    assert {i["job_id"] for i in body["items"]} == {"b", "c"}


async def test_filter_forbidden_operator_422(api):
    http, _, _ = api
    resp = await http.post(
        "/api/jobs/filter", json={"filter": {"$where": "1==1"}}
    )
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "validation_error"


async def test_filter_pagination(api):
    http, conn, settings = api
    await _seed(conn, settings, [make_job(f"job-{i}", status="x") for i in range(5)])
    resp = await http.post(
        "/api/jobs/filter",
        json={"filter": {"status": "x"}, "page": 1, "page_size": 2},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["items"]) == 2
    assert body["total"] == 5


async def test_filter_read_only_unaffected(api):
    http, conn, settings = api
    settings.read_only = True
    await _seed(conn, settings, [make_job("a", status="active")])
    resp = await http.post("/api/jobs/filter", json={"filter": {"status": "active"}})
    assert resp.status_code == 200
