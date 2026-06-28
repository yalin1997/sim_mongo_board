"""Router-level auth gate over the jobs routes (reads AND writes)."""
from __future__ import annotations

from app.core.jwt import create_token
from tests.conftest import client_for, make_job


async def _seed(connection, settings, docs):
    coll = connection.get_collection(settings.collection_name)
    await coll.insert_many(docs)


async def test_read_without_actor_is_401(settings):
    async with client_for(settings) as (http, conn):
        await _seed(conn, settings, [make_job("a")])
        resp = await http.get("/api/jobs")
        assert resp.status_code == 401
        assert resp.json()["error"]["code"] == "unauthorized"


async def test_read_with_actor_header_ok(settings):
    async with client_for(settings) as (http, conn):
        await _seed(conn, settings, [make_job("a")])
        resp = await http.get("/api/jobs", headers={"X-Actor": "alice"})
        assert resp.status_code == 200


async def test_write_without_actor_is_401(settings):
    async with client_for(settings) as (http, conn):
        await _seed(conn, settings, [make_job("a", version=0, status="open")])
        resp = await http.put(
            "/api/jobs/a",
            json={"patch": {"status": "done"}, "expected_version": 0},
        )
        assert resp.status_code == 401


async def test_health_is_exempt_from_gate(settings):
    async with client_for(settings) as (http, _):
        resp = await http.get("/api/health/live")
        assert resp.status_code == 200


async def test_cookie_auth_works_when_enabled(fallback_settings):
    s = fallback_settings
    async with client_for(s) as (http, conn):
        await _seed(conn, s, [make_job("a")])
        login = await http.post(
            "/api/auth/login",
            json={"username": "admin", "password": "correct-horse-battery-staple"},
        )
        assert login.status_code == 200
        # cookie now stored on the client; no X-Actor header sent
        resp = await http.get("/api/jobs")
        assert resp.status_code == 200


async def test_cookie_ignored_when_fallback_disabled(settings, fallback_settings):
    # A valid token minted with the enabled app's secret must be ignored by a
    # disabled app — the gate skips the cookie path entirely.
    token = create_token("admin", fallback_settings.jwt_secret, 8)
    async with client_for(settings) as (http, conn):
        await _seed(conn, settings, [make_job("a")])
        http.cookies.set("job_board_token", token)
        resp = await http.get("/api/jobs")
        assert resp.status_code == 401
