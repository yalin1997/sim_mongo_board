"""Unit tests for the PyJWT token helpers (app/core/jwt.py)."""
from __future__ import annotations

import pytest

from app.core.errors import UnauthorizedError
from app.core.jwt import create_token, decode_token

SECRET = "test-secret-value"


def test_roundtrip_preserves_actor():
    token = create_token("alice", SECRET, ttl_hours=8)
    payload = decode_token(token, SECRET)
    assert payload["sub"] == "alice"


def test_token_carries_expiry_claim():
    token = create_token("alice", SECRET, ttl_hours=8)
    payload = decode_token(token, SECRET)
    assert "exp" in payload


def test_expired_token_is_rejected():
    token = create_token("alice", SECRET, ttl_hours=-1)  # already expired
    with pytest.raises(UnauthorizedError):
        decode_token(token, SECRET)


def test_wrong_secret_is_rejected():
    token = create_token("alice", SECRET, ttl_hours=8)
    with pytest.raises(UnauthorizedError):
        decode_token(token, "a-different-secret")


def test_garbage_token_is_rejected():
    with pytest.raises(UnauthorizedError):
        decode_token("not-a-jwt", SECRET)
