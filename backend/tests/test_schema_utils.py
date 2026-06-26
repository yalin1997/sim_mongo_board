"""Unit tests for the dynamic-schema flattening helpers."""
from __future__ import annotations

from app.repositories.schema_utils import (
    collect_schema,
    flatten_keys,
    order_schema,
)


def test_flatten_keys_top_level_only_at_depth_1():
    doc = {"job_id": "a", "meta": {"x": 1}}
    assert flatten_keys(doc, max_depth=1) == {"job_id", "meta"}


def test_flatten_keys_descends_to_max_depth():
    doc = {"job_id": "a", "meta": {"x": 1, "deep": {"y": 2}}}
    keys = flatten_keys(doc, max_depth=2)
    assert "meta" in keys
    assert "meta.x" in keys
    assert "meta.deep" in keys
    # depth 2 must not expand meta.deep.y
    assert "meta.deep.y" not in keys


def test_flatten_keys_excludes_id():
    assert "_id" not in flatten_keys({"_id": 1, "job_id": "a"}, max_depth=2)


def test_flatten_keys_treats_lists_as_leaves():
    keys = flatten_keys({"tags": [{"k": 1}]}, max_depth=3)
    assert keys == {"tags"}


def test_collect_schema_unions_keys_across_docs():
    docs = [{"job_id": "a", "x": 1}, {"job_id": "b", "y": 2}]
    assert collect_schema(docs, max_depth=2) == {"job_id", "x", "y"}


def test_order_schema_pins_job_id_first():
    assert order_schema({"z", "job_id", "a"}) == ["job_id", "a", "z"]


def test_order_schema_without_job_id():
    assert order_schema({"z", "a"}) == ["a", "z"]
