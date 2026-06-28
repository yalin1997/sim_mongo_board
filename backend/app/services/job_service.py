"""JobService — business logic for browsing, searching, and editing jobs."""
from __future__ import annotations

import time
from typing import Any

from app.core.config import Settings
from app.core.errors import (
    ConflictError,
    NotFoundError,
    ReadOnlyError,
    ValidationError,
)
from app.repositories.job_repository import JobRepository
from app.repositories.schema_utils import order_schema
from app.security.mongo_guards import (
    escape_regex,
    reject_operator_keys,
    strip_forbidden_keys,
    validate_patch_keys,
    validate_read_filter,
)
from app.services.audit_service import AuditService

# Upper bound on the length of a search query (defence against huge regexes).
MAX_QUERY_LENGTH = 200


def serialize_doc(doc: dict[str, Any] | None) -> dict[str, Any] | None:
    """Make a Mongo document JSON-serialisable (ObjectId -> str)."""
    if doc is None:
        return None
    out = dict(doc)
    if "_id" in out:
        out["_id"] = str(out["_id"])
    out.setdefault("_version", 0)
    return out


def _page_response(
    docs: list[dict[str, Any]],
    *,
    page: int,
    page_size: int,
    total: int,
    estimated: bool,
) -> dict[str, Any]:
    """Build the standard paginated list payload."""
    return {
        "items": [serialize_doc(d) for d in docs],
        "page": page,
        "page_size": page_size,
        "total": total,
        "estimated": estimated,
    }


class JobService:
    """Coordinates the job repository, audit service, and safety settings."""

    def __init__(
        self,
        repository: JobRepository,
        audit_service: AuditService,
        settings: Settings,
    ):
        self._repo = repository
        self._audit = audit_service
        self._settings = settings
        self._schema_cache: tuple[float, list[str]] | None = None
        self._schema_ttl = 30.0  # seconds

    # ------------------------------------------------------------------ schema
    async def get_schema(self, *, force: bool = False) -> list[str]:
        """Return the sorted unique key list, ``job_id`` pinned first (cached)."""
        now = time.monotonic()
        if not force and self._schema_cache is not None:
            ts, cached = self._schema_cache
            if now - ts < self._schema_ttl:
                return cached
        keys = await self._repo.sample_schema(
            self._settings.schema_sample_size, self._settings.schema_max_depth
        )
        ordered = order_schema(keys, pin_first="job_id")
        self._schema_cache = (now, ordered)
        return ordered

    # ------------------------------------------------------------------- lists
    def _clamp_page(self, page: int, page_size: int) -> tuple[int, int]:
        page = max(1, page)
        page_size = max(1, min(page_size, self._settings.max_page_size))
        return page, page_size

    async def list_jobs(self, page: int, page_size: int) -> dict[str, Any]:
        page, page_size = self._clamp_page(page, page_size)
        skip = (page - 1) * page_size
        docs = await self._repo.find_all(
            skip=skip, limit=page_size, sort=[("job_id", 1)]
        )
        total = await self._repo.count(estimated=True)
        return _page_response(
            docs, page=page, page_size=page_size, total=total, estimated=True
        )

    # ------------------------------------------------------------------ search
    async def build_search_filter(
        self, q: str, field: str | None
    ) -> dict[str, Any]:
        """Build a sanitised Mongo filter for a search query.

        For a single ``field`` the query is escaped and matched as a case-
        insensitive ``$regex``. For an all-fields search (``field`` is
        ``None``/``"all"``) the filter is a ``$text`` search when the wildcard
        text index is enabled (so the index is actually used), otherwise an
        ``$or`` of escaped regexes across every schema key.
        """
        if q is None or not q.strip():
            raise ValidationError("Search query must not be empty")
        if len(q) > MAX_QUERY_LENGTH:
            raise ValidationError("Search query is too long")

        schema = await self.get_schema()

        if field and field != "all":
            if field not in schema:
                raise ValidationError(f"Unknown search field {field!r}")
            return {field: {"$regex": escape_regex(q), "$options": "i"}}

        # All-fields search: prefer the text index when it exists.
        if self._settings.enable_text_index:
            return {"$text": {"$search": q}}

        regex = {"$regex": escape_regex(q), "$options": "i"}
        if not schema:
            return {"job_id": regex}
        return {"$or": [{key: regex} for key in schema]}

    async def _search_page(
        self, filter: dict[str, Any], page: int, page_size: int
    ) -> dict[str, Any]:
        """Run a pre-built filter and return a paginated payload."""
        page, page_size = self._clamp_page(page, page_size)
        skip = (page - 1) * page_size
        docs = await self._repo.search(filter, skip=skip, limit=page_size)
        total = await self._repo.count(filter, estimated=False)
        return _page_response(
            docs, page=page, page_size=page_size, total=total, estimated=False
        )

    async def search_jobs(
        self, q: str, field: str | None, page: int, page_size: int
    ) -> dict[str, Any]:
        filter = await self.build_search_filter(q, field)
        return await self._search_page(filter, page, page_size)

    # -------------------------------------------------------------- json filter
    async def filter_jobs(
        self, filter_obj: dict[str, Any], page: int, page_size: int
    ) -> dict[str, Any]:
        validate_read_filter(filter_obj)
        return await self._search_page(filter_obj, page, page_size)

    # -------------------------------------------------------------------- read
    async def get_job(self, job_id: str) -> dict[str, Any]:
        doc = await self._repo.get_by_job_id(job_id)
        if doc is None:
            raise NotFoundError(f"Job {job_id!r} not found")
        return serialize_doc(doc)

    # ------------------------------------------------------------------- write
    async def update_job(
        self,
        job_id: str,
        patch: dict[str, Any],
        expected_version: int,
        actor: str,
    ) -> dict[str, Any]:
        """Apply a guarded, optimistic-concurrency update and audit it."""
        if self._settings.read_only:
            raise ReadOnlyError("Service is in read-only mode; edits are disabled")

        # 1. Sanitise the patch.
        reject_operator_keys(patch)
        patch = strip_forbidden_keys(patch)
        if not patch:
            raise ValidationError("Patch contains no writable fields")

        # 2. Snapshot the "before": it is both the audit baseline and the source
        #    of truth for which keys exist. The sampled schema is probabilistic
        #    and can miss rarely-present fields, so a field that genuinely lives
        #    on this document must always be writable.
        before = await self._repo.get_by_job_id(job_id)
        if before is None:
            raise NotFoundError(f"Job {job_id!r} not found")

        schema = await self.get_schema()
        validate_patch_keys(patch, set(schema) | set(before.keys()))

        # 3. Optimistic update.
        updated = await self._repo.update(job_id, patch, expected_version)
        if updated is None:
            raise ConflictError(
                "Job was modified since it was loaded; reload and retry"
            )

        # 4. Audit the change.
        await self._audit.record(
            job_id=job_id,
            actor=actor,
            before=serialize_doc(before),
            after=serialize_doc(updated),
        )
        return serialize_doc(updated)

    # ------------------------------------------------------------------- audit
    async def get_history(self, job_id: str, limit: int = 50) -> list[dict[str, Any]]:
        rows = await self._audit.history(job_id, limit)
        result = []
        for row in rows:
            row = dict(row)
            row.pop("_id", None)
            if "ts" in row and not isinstance(row["ts"], str):
                row["ts"] = row["ts"].isoformat()
            result.append(row)
        return result
