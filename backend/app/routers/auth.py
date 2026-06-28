"""Fallback username/password auth: login / logout / me.

Exempt from the jobs gate (login must be reachable unauthenticated). ``me``
opts into ``resolve_actor`` itself so the frontend can tell whether the current
request is authenticated.
"""
# NOTE: no ``from __future__ import annotations`` here — the slowapi
# ``@limiter.limit`` wrapper resolves string annotations against slowapi's
# module globals, where ``LoginRequest`` is undefined. Concrete annotations
# keep FastAPI's dependency introspection working.
import bcrypt
from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel

from app.core.config import Settings
from app.core.errors import NotFoundError, UnauthorizedError
from app.core.jwt import create_token
from app.core.ratelimit import LOGIN_RATE_LIMIT, limiter
from app.dependencies import COOKIE_NAME, get_app_settings, resolve_actor

router = APIRouter(prefix="/api/auth", tags=["auth"])


class LoginRequest(BaseModel):
    username: str
    password: str


def _verify_credentials(body: LoginRequest, settings: Settings) -> bool:
    """Constant-ish credential check: always run bcrypt to avoid user enumeration."""
    try:
        password_ok = bcrypt.checkpw(
            body.password.encode(), settings.admin_password_hash.encode()
        )
    except ValueError:
        password_ok = False
    return body.username == settings.admin_username and password_ok


@router.post("/login")
@limiter.limit(LOGIN_RATE_LIMIT)
async def login(
    request: Request,
    body: LoginRequest,
    response: Response,
    settings: Settings = Depends(get_app_settings),
) -> dict:
    if not settings.fallback_auth_enabled:
        raise NotFoundError("Password login is disabled")
    if not _verify_credentials(body, settings):
        raise UnauthorizedError("Invalid username or password")

    token = create_token(
        body.username, settings.jwt_secret, settings.jwt_ttl_hours
    )
    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="strict",
        max_age=settings.jwt_ttl_hours * 3600,
    )
    return {"actor": body.username}


@router.post("/logout")
async def logout(
    response: Response,
    settings: Settings = Depends(get_app_settings),
) -> dict:
    response.delete_cookie(
        key=COOKIE_NAME,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="strict",
    )
    return {"ok": True}


@router.get("/me")
async def me(actor: str = Depends(resolve_actor)) -> dict:
    return {"actor": actor}
