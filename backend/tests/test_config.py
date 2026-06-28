"""Settings tests for the fallback-auth configuration block."""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_fallback_disabled_by_default():
    s = Settings()
    assert s.fallback_auth_enabled is False
    assert s.jwt_ttl_hours == 8
    assert s.cookie_secure is True


def test_enabled_without_credentials_is_rejected():
    with pytest.raises(ValidationError):
        Settings(fallback_auth_enabled=True)


def test_enabled_with_partial_credentials_is_rejected():
    with pytest.raises(ValidationError):
        Settings(
            fallback_auth_enabled=True,
            admin_username="admin",
            # admin_password_hash missing
            jwt_secret="s",
        )


def test_enabled_with_all_credentials_is_accepted():
    s = Settings(
        fallback_auth_enabled=True,
        admin_username="admin",
        admin_password_hash="$2b$12$abcdefghijklmnopqrstuv",
        jwt_secret="super-secret",
    )
    assert s.fallback_auth_enabled is True
    assert s.admin_username == "admin"
