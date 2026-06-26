"""Unit tests for the pure NoSQL-injection / regex guards."""
from __future__ import annotations

import pytest

from app.core.errors import ValidationError
from app.security.mongo_guards import (
    FORBIDDEN_WRITE_KEYS,
    escape_regex,
    reject_operator_keys,
    strip_forbidden_keys,
    validate_patch_keys,
    validate_read_filter,
)


def test_escape_regex_treats_metacharacters_literally():
    assert escape_regex(".*") == r"\.\*"
    assert escape_regex("a+b") == r"a\+b"


def test_reject_operator_keys_blocks_dollar():
    with pytest.raises(ValidationError):
        reject_operator_keys({"$where": "1"})


def test_reject_operator_keys_blocks_dotted_path():
    with pytest.raises(ValidationError):
        reject_operator_keys({"a.b": 1})


def test_reject_operator_keys_allows_plain_keys():
    reject_operator_keys({"status": "done", "owner": "ops"})


def test_validate_patch_keys_rejects_unknown():
    with pytest.raises(ValidationError):
        validate_patch_keys({"nope": 1}, {"status", "owner"})


def test_validate_patch_keys_rejects_forbidden():
    for key in FORBIDDEN_WRITE_KEYS:
        with pytest.raises(ValidationError):
            validate_patch_keys({key: "x"}, {key, "status"})


def test_validate_patch_keys_accepts_known():
    validate_patch_keys({"status": "x"}, {"status", "owner"})


def test_strip_forbidden_keys_removes_protected_fields():
    cleaned = strip_forbidden_keys(
        {"status": "done", "_id": 1, "job_id": "a", "_version": 3}
    )
    assert cleaned == {"status": "done"}


# ------------------------------------------------------------------ validate_read_filter

def test_validate_read_filter_allows_equality():
    validate_read_filter({"status": "active"})


def test_validate_read_filter_allows_or():
    validate_read_filter({"$or": [{"status": "active"}, {"region": "us"}]})


def test_validate_read_filter_allows_comparison():
    validate_read_filter({"count": {"$gt": 1}})


def test_validate_read_filter_blocks_where():
    with pytest.raises(ValidationError, match="not allowed"):
        validate_read_filter({"$where": "1==1"})


def test_validate_read_filter_blocks_nested_forbidden():
    with pytest.raises(ValidationError, match="not allowed"):
        validate_read_filter({"field": {"$where": "1==1"}})


def test_validate_read_filter_blocks_excessive_depth():
    obj: dict = {}
    node = obj
    for _ in range(12):
        node["x"] = {}
        node = node["x"]
    with pytest.raises(ValidationError, match="deeply nested"):
        validate_read_filter(obj)


def test_validate_read_filter_escapes_regex_in_place():
    f = {"name": {"$regex": "a.*b"}}
    validate_read_filter(f)
    assert f["name"]["$regex"] == r"a\.\*b"
