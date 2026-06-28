"""Process-wide rate limiter (slowapi) for the password-login endpoint.

Kept in its own module so both the router (which decorates the endpoint) and
the app factory (which registers the limiter + handler) import the *same*
``Limiter`` instance without a circular import.
"""
from __future__ import annotations

from slowapi import Limiter
from slowapi.util import get_remote_address

# 5 requests / minute / IP. Behind a proxy the key is the proxy IP unless
# derived from X-Forwarded-For — acceptable for a fallback path.
LOGIN_RATE_LIMIT = "5/minute"

limiter = Limiter(key_func=get_remote_address)
