"""NoSQL-injection guards, regex escaping, and write-key allowlisting.

These are pure functions so they can be unit-tested in isolation.
"""
from __future__ import annotations

import re
from typing import Any

from app.core.errors import ValidationError

# Keys that must never be written through the update API.
FORBIDDEN_WRITE_KEYS: frozenset[str] = frozenset({"_id", "job_id", "_version"})

# Operators permitted in a user-supplied read filter.
ALLOWED_OPERATORS: frozenset[str] = frozenset({
    "$eq", "$ne", "$gt", "$gte", "$lt", "$lte",
    "$in", "$nin", "$and", "$or", "$not", "$nor",
    "$regex", "$options",
})


def escape_regex(text: str) -> str:
    """Escape user input before it is used inside a MongoDB ``$regex``.

    Treats every character literally, preventing ReDoS and unintended matches
    from regex metacharacters (e.g. ``.*``).
    """
    if not isinstance(text, str):
        raise ValidationError("Search text must be a string")
    return re.escape(text)


def reject_operator_keys(patch: dict) -> None:
    """Reject a patch containing Mongo operator (``$``) or dotted (``.``) keys.

    Such keys would allow NoSQL-injection or writes to nested/dotted paths.
    """
    if not isinstance(patch, dict):
        raise ValidationError("Patch must be an object")
    for key in patch:
        if not isinstance(key, str):
            raise ValidationError("Patch keys must be strings")
        if key.startswith("$"):
            raise ValidationError(f"Operator keys are not allowed: {key!r}")
        if "." in key:
            raise ValidationError(f"Dotted keys are not allowed: {key!r}")


def validate_patch_keys(patch: dict, allowed_keys: set[str]) -> None:
    """Ensure every patch key is a known schema key (allowlist enforcement)."""
    allowed = set(allowed_keys)
    for key in patch:
        if key in FORBIDDEN_WRITE_KEYS:
            raise ValidationError(f"Key {key!r} cannot be modified")
        if key not in allowed:
            raise ValidationError(f"Unknown key {key!r} is not in the schema")


def strip_forbidden_keys(patch: dict) -> dict:
    """Return a copy of ``patch`` with forbidden write keys removed."""
    return {k: v for k, v in patch.items() if k not in FORBIDDEN_WRITE_KEYS}


def validate_read_filter(obj: Any, *, _depth: int = 0) -> None:
    """Recursively validate a MongoDB read filter.

    Whitelists only safe comparison/logical operators. Mutates $regex
    values in-place via re.escape() to prevent ReDoS.
    Raises ValidationError for any disallowed operator or excessive nesting.
    """
    if _depth > 10:
        raise ValidationError("Filter too deeply nested")
    if isinstance(obj, dict):
        for key, value in obj.items():
            if key.startswith("$"):
                if key not in ALLOWED_OPERATORS:
                    raise ValidationError(f"Operator {key!r} is not allowed")
                if key == "$regex" and isinstance(value, str):
                    obj[key] = re.escape(value)
            validate_read_filter(value, _depth=_depth + 1)
    elif isinstance(obj, list):
        for item in obj:
            validate_read_filter(item, _depth=_depth + 1)
