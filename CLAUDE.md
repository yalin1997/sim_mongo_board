# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Backend

```bash
cd backend
uv venv .venv && source .venv/bin/activate   # system venv is broken; use uv
pip install -r requirements.txt
pytest                          # all tests (in-memory Mongo via mongomock-motor — no real DB needed)
pytest tests/test_api.py        # single test file
uvicorn app.main:app --reload   # http://localhost:8000
```

Tests use `mongomock-motor` (no real MongoDB required). `pytest.ini` sets `asyncio_mode = auto`.

## Frontend

```bash
cd frontend
npm install
npm run dev      # http://localhost:5173 (proxies /api → backend:8000)
npm run build    # tsc typecheck + production build
```

## Docker (prod-like)

```bash
docker compose up --build
# frontend: http://localhost:8080   backend: http://localhost:8000
```

## Architecture

### Backend layering: Repository → Service → Router

- `app/core/` — config (Pydantic Settings), Motor singleton (`MongoDBConnection`), structured logging, `AppError` hierarchy
- `app/repositories/` — raw MongoDB ops only; no business logic
- `app/services/` — business logic (schema caching, search filter building, optimistic concurrency, audit recording)
- `app/security/mongo_guards.py` — pure functions: `escape_regex`, `reject_operator_keys`, `validate_patch_keys`; unit-tested independently
- `app/routers/` — thin FastAPI routers; receive services via dependency injection
- `app/dependencies.py` — composition root; wires `JobRepository → AuditRepository → AuditService → JobService`
- `app/main.py` — `create_app(settings)` factory used by both production and tests

### Dependency injection pattern

Tests inject a `FakeConnection` (mongomock-backed) by calling `create_app(settings)` and overriding `app.state.mongo` directly. See `tests/conftest.py`.

### Dynamic schema

`GET /api/schema` uses `$sample` aggregation (random docs, not first-N) to discover all keys across the collection. Results are flattened to dotted paths up to `SCHEMA_MAX_DEPTH`. The frontend derives table columns, search field dropdown, and edit form fields entirely from this endpoint — `job_id` is always pinned first.

### Optimistic concurrency

Every document carries `_version`. Updates use `find_one_and_update({job_id, _version: expected}, {$set: patch, $inc: {_version: 1}})`. A mismatch means someone else saved first → `409 Conflict`. The UI surfaces this with a reload prompt.

### Key safety invariants

- `READ_ONLY=true` in `.env` blocks all writes (returns 403). **Edits are OFF by default.**
- Update patches are validated by `reject_operator_keys` (no `$` or dotted keys) and `validate_patch_keys` (key must be in the discovered schema **or** present on the target document — the sampled schema is probabilistic, so a field that genuinely exists on the doc is always writable); `_id`, `job_id`, `_version` can never be written.
- Search input is `re.escape`-d before entering a `$regex`.
- Audit log (`job_audit` collection) is append-only; recorded after every successful update with before/after diff and `actor` from the `X-Actor` header (SSO proxy).

### Error shape

All errors: `{ "error": { "code", "message", "request_id" } }`. Every response carries `X-Request-ID`.

### Frontend data flow

- `src/lib/api.ts` — typed fetch wrappers for all endpoints
- `src/hooks/useSchema.ts` — fetches and caches the dynamic schema
- `src/hooks/useJobs.ts` — paginated list + search state; reflects `q`/`field`/`page` in URL params
- TanStack Query for fetching/caching/invalidation; TanStack Virtual for row virtualization

## Key `.env` settings (backend)

| Variable | Default | Effect |
|---|---|---|
| `READ_ONLY` | `true` | Block writes (403) until set to `false` |
| `ACTOR_HEADER` | `X-Actor` | Header the SSO proxy sets for audit `actor` |
| `CORS_ALLOW_ORIGINS` | `http://localhost:5173` | Explicit allowlist — never `*` |
| `SCHEMA_SAMPLE_SIZE` | `200` | Docs sampled for schema discovery |
| `ENABLE_TEXT_INDEX` | `false` | MongoDB `$text` index; falls back to `$regex` if off |
