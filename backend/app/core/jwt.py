"""JWT token helpers backed by PyJWT (HS256).

Kept deliberately small: the auth router signs a token on login and the
``resolve_actor`` dependency decodes it on every gated request.
"""
from __future__ import annotations

import datetime as _dt

import jwt

from app.core.errors import UnauthorizedError

ALGORITHM = "HS256"


def create_token(actor: str, secret: str, ttl_hours: int) -> str:
    """Sign a JWT whose ``sub`` claim is the actor, expiring in ``ttl_hours``."""
    now = _dt.datetime.now(_dt.timezone.utc)
    payload = {
        "sub": actor,
        "iat": now,
        "exp": now + _dt.timedelta(hours=ttl_hours),
    }
    return jwt.encode(payload, secret, algorithm=ALGORITHM)


def decode_token(token: str, secret: str) -> dict:
    """Decode and verify a JWT, returning its claims.

    Raises ``UnauthorizedError`` if the token is expired, tampered with, or
    otherwise invalid — callers translate that into a ``401``.
    """
    try:
        return jwt.decode(token, secret, algorithms=[ALGORITHM])
    except jwt.PyJWTError as exc:
        raise UnauthorizedError("Invalid or expired token") from exc
