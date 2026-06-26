"""Helpers for deriving a dynamic schema (dotted key paths) from documents."""
from __future__ import annotations

from typing import Any, Iterable


def flatten_keys(doc: dict, max_depth: int) -> set[str]:
    """Flatten a document's keys into dotted paths up to ``max_depth``.

    ``max_depth`` is 1-based: depth 1 returns only top-level keys, depth 2
    descends one level into nested objects, etc. ``_id`` is excluded because it
    is never part of the user-facing schema. Lists are treated as leaf values
    (their internal structure is not expanded).
    """
    keys: set[str] = set()

    def _walk(obj: dict, prefix: str, depth: int) -> None:
        for key, value in obj.items():
            if prefix == "" and key == "_id":
                continue
            path = f"{prefix}{key}"
            keys.add(path)
            if isinstance(value, dict) and depth < max_depth:
                _walk(value, f"{path}.", depth + 1)

    _walk(doc, "", 1)
    return keys


def collect_schema(docs: Iterable[dict], max_depth: int) -> set[str]:
    """Union of flattened keys across many documents."""
    result: set[str] = set()
    for doc in docs:
        result |= flatten_keys(doc, max_depth)
    return result


def order_schema(keys: Iterable[str], *, pin_first: str = "job_id") -> list[str]:
    """Return a sorted key list with ``pin_first`` (if present) pinned first."""
    unique = set(keys)
    ordered = sorted(k for k in unique if k != pin_first)
    if pin_first in unique:
        return [pin_first, *ordered]
    return ordered


def is_scalar(value: Any) -> bool:
    """True for values that make sense as string-searchable / table cells."""
    return not isinstance(value, (dict, list))
