"""Auth router: login / logout / me, plus rate limiting."""
from __future__ import annotations

from tests.conftest import TEST_PASSWORD, client_for


async def test_login_success_sets_httponly_cookie(fallback_settings):
    async with client_for(fallback_settings) as (http, _):
        resp = await http.post(
            "/api/auth/login",
            json={"username": "admin", "password": TEST_PASSWORD},
        )
        assert resp.status_code == 200
        assert resp.json()["actor"] == "admin"
        set_cookie = resp.headers.get("set-cookie", "")
        assert "job_board_token=" in set_cookie
        assert "httponly" in set_cookie.lower()
        assert "samesite=strict" in set_cookie.lower()


async def test_login_wrong_password_is_401(fallback_settings):
    async with client_for(fallback_settings) as (http, _):
        resp = await http.post(
            "/api/auth/login",
            json={"username": "admin", "password": "wrong"},
        )
        assert resp.status_code == 401
        assert resp.json()["error"]["code"] == "unauthorized"


async def test_login_unknown_user_is_401(fallback_settings):
    async with client_for(fallback_settings) as (http, _):
        resp = await http.post(
            "/api/auth/login",
            json={"username": "ghost", "password": TEST_PASSWORD},
        )
        assert resp.status_code == 401


async def test_login_when_disabled_is_404(settings):
    async with client_for(settings) as (http, _):
        resp = await http.post(
            "/api/auth/login",
            json={"username": "admin", "password": TEST_PASSWORD},
        )
        assert resp.status_code == 404


async def test_me_returns_actor_from_header(settings):
    async with client_for(settings) as (http, _):
        resp = await http.get("/api/auth/me", headers={"X-Actor": "sso-user"})
        assert resp.status_code == 200
        assert resp.json()["actor"] == "sso-user"


async def test_me_returns_actor_from_cookie(fallback_settings):
    async with client_for(fallback_settings) as (http, _):
        await http.post(
            "/api/auth/login",
            json={"username": "admin", "password": TEST_PASSWORD},
        )
        resp = await http.get("/api/auth/me")
        assert resp.status_code == 200
        assert resp.json()["actor"] == "admin"


async def test_me_unauthenticated_is_401(fallback_settings):
    async with client_for(fallback_settings) as (http, _):
        resp = await http.get("/api/auth/me")
        assert resp.status_code == 401


async def test_logout_clears_cookie_and_deauthenticates(fallback_settings):
    async with client_for(fallback_settings) as (http, _):
        await http.post(
            "/api/auth/login",
            json={"username": "admin", "password": TEST_PASSWORD},
        )
        logout = await http.post("/api/auth/logout")
        assert logout.status_code == 200
        assert "job_board_token=" in logout.headers.get("set-cookie", "")
        # session is gone
        me = await http.get("/api/auth/me")
        assert me.status_code == 401


async def test_login_is_rate_limited(fallback_settings):
    async with client_for(fallback_settings) as (http, _):
        statuses = []
        for _ in range(6):
            r = await http.post(
                "/api/auth/login",
                json={"username": "admin", "password": "wrong"},
            )
            statuses.append(r.status_code)
        assert statuses[:5] == [401, 401, 401, 401, 401]
        assert statuses[5] == 429
        assert r.json()["error"]["code"] == "rate_limited"
