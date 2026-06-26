# Plan: Mongo Job Operation Board

## Context
Operations team needs a web board to browse and search all jobs in a MongoDB `jobs` collection. When users report problems, ops needs to quickly locate a specific job by any field. Jobs have a dynamic JSON schema (only `job_id` is guaranteed), so the UI columns must be derived at runtime after connecting to MongoDB.

## Stack
- **Frontend**: Vite + React + TypeScript, shadcn/ui + Tailwind CSS
- **Backend**: Python FastAPI, object-oriented design, Motor (async MongoDB driver)
- **Config**: `.env` at project root (one `.env` per service)

## Production Target
**Internal tool on a trusted network** (intranet / VPN, users are trusted ops staff).
Heavy auth / RBAC is out of scope, **but** because this tool edits the live production
`jobs` collection, the following are in scope and treated as required:
audit logging, concurrency control (lost-update prevention), search performance &
safety (indexes + regex escaping), NoSQL-injection guards, consistent error handling,
structured logging, correct dynamic-schema sampling, basic automated tests, and a
container-based deploy. A **read-only safety switch** defaults edits OFF.

---

## Project Structure

```
mongo_job_operation_board/
├── backend/
│   ├── app/
│   │   ├── main.py                  # FastAPI app factory, CORS, lifespan, error handlers
│   │   ├── core/
│   │   │   ├── config.py            # Pydantic Settings (reads .env)
│   │   │   ├── database.py          # MongoDBConnection singleton (Motor)
│   │   │   ├── logging.py           # Structured (JSON) logging + request-id middleware
│   │   │   └── errors.py            # AppError hierarchy + FastAPI exception handlers
│   │   ├── models/
│   │   │   ├── job.py               # Pydantic response/request models
│   │   │   └── audit.py             # AuditLog model (who/when/what changed)
│   │   ├── repositories/
│   │   │   ├── job_repository.py    # JobRepository — raw MongoDB ops
│   │   │   └── audit_repository.py  # AuditRepository — append-only change log
│   │   ├── services/
│   │   │   ├── job_service.py       # JobService — business logic
│   │   │   └── audit_service.py     # AuditService — record + query history
│   │   ├── security/
│   │   │   └── mongo_guards.py      # NoSQL-injection guard, regex escaping, key allowlist
│   │   └── routers/
│   │       ├── jobs.py              # FastAPI router (injected service)
│   │       └── health.py           # liveness + readiness probes
│   ├── tests/
│   │   ├── conftest.py             # mongomock / testcontainers fixtures
│   │   ├── test_job_repository.py
│   │   ├── test_job_service.py
│   │   └── test_api.py             # httpx ASGI integration tests
│   ├── requirements.txt
│   ├── Dockerfile
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── lib/
│   │   │   └── api.ts               # Typed fetch wrappers for all endpoints
│   │   ├── hooks/
│   │   │   ├── useJobs.ts           # paginated job list + search state
│   │   │   └── useSchema.ts         # fetch & cache dynamic schema
│   │   ├── components/
│   │   │   ├── JobTable.tsx         # Dynamic column table (shadcn Table)
│   │   │   ├── SearchBar.tsx        # Global search input + field filter
│   │   │   ├── JobDetailDrawer.tsx  # Slide-in drawer for a selected job
│   │   │   ├── RawJsonView.tsx      # Pretty-printed JSON panel
│   │   │   └── EditJobForm.tsx      # Dynamic form built from schema keys
│   │   ├── App.tsx
│   │   └── main.tsx
│   ├── package.json
│   ├── vite.config.ts               # proxy /api → backend:8000
│   └── .env.example
├── docker-compose.yml               # mongo + backend + frontend for local/prod-like run
└── README.md
```

---

## Backend OOP Design

### `core/database.py` — `MongoDBConnection`
- Singleton that holds a `Motor AsyncIOMotorClient`
- `connect()` / `disconnect()` called from FastAPI lifespan
- Configured pool: `maxPoolSize`, `serverSelectionTimeoutMS`, `connectTimeoutMS` from settings
- `connect()` runs `ensure_indexes()` once at startup (see Indexes below)
- Exposes `get_collection(name)`, `ping()` (used by readiness probe)

### `security/mongo_guards.py` — injection & regex safety (pure functions, unit-tested)
- `escape_regex(text) → str` — escapes user input before it enters a `$regex` (prevents ReDoS / unintended matches)
- `reject_operator_keys(patch: dict)` — raises if any key starts with `$` or contains `.` (NoSQL-injection / dotted-path write guard)
- `validate_patch_keys(patch, allowed_keys)` — only known schema keys may be written
- Forbidden write keys: `_id`, `job_id`, `_version`

### `repositories/job_repository.py` — `JobRepository`
- Receives collection via constructor injection
- Methods:
  - `find_all(skip, limit, sort) → list[dict]`
  - `search(filter: dict, skip, limit) → list[dict]` — filter is **built by the service** (already escaped); repo just executes
  - `get_by_job_id(job_id) → dict | None`
  - `update(job_id, patch, expected_version) → dict | None` — **optimistic concurrency**: condition `{job_id, _version: expected_version}`, `$set` patch + `$inc {_version: 1}`, `find_one_and_update(return_document=AFTER)`; returns `None` on version mismatch → service raises `409 Conflict`
  - `count(filter, *, estimated=False) → int` — uses `estimated_document_count()` for the unfiltered list (fast), real `count_documents` only for filtered searches with a cap
  - `sample_schema(sample_size) → list[str]` — uses `$sample` aggregation (random, not first-N) to reduce missed keys; flattens **nested** keys to dotted paths up to a depth limit

### `services/job_service.py` — `JobService`
- Owns a `JobRepository`, an `AuditService`, and `settings`
- Handles serialization (ObjectId → str; injects `_version` into responses)
- `get_schema()` — sorted unique key list, `job_id` pinned first; cached with short TTL
- `build_search_filter(q, field)` — escapes `q`, builds `$or` of `$regex` over schema string fields, or a single-field filter; **rejects** empty/oversized queries
- `search_jobs(q, field, page, page_size)` — clamps `page_size` to a max (e.g. 100)
- `update_job(job_id, patch, expected_version, actor)`:
  1. block if `READ_ONLY=true`
  2. `reject_operator_keys` + `validate_patch_keys` + strip forbidden keys
  3. call repo update with `expected_version`
  4. on success, `AuditService.record(...)` the before/after diff
  5. return updated doc; on mismatch raise `ConflictError`

### `services/audit_service.py` + `repositories/audit_repository.py`
- Append-only `job_audit` collection: `{ job_id, actor, action, before, after, changed_keys, ts }`
- `record(...)` called after every successful update
- `history(job_id, limit)` powers the audit endpoint
- `actor` taken from a configurable header (e.g. `X-Actor`, populated by intranet SSO proxy) or `"unknown"` fallback

### Indexes (`ensure_indexes()` at startup)
- Unique index on `job_id`
- `_version` carried on every doc (default 0 via migration / on first write)
- Optional MongoDB `$text` index for fast full-text search (configurable; falls back to `$regex` if absent)
- Index on `job_audit.job_id + ts`

### API Endpoints
| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/api/health/live` | Liveness (process up) |
| `GET` | `/api/health/ready` | Readiness — MongoDB ping; 503 if DB unreachable |
| `GET` | `/api/schema` | Dynamic key list from `$sample` docs |
| `GET` | `/api/jobs` | Paginated job list (`?page=1&page_size=20`) |
| `GET` | `/api/jobs/search` | Search (`?q=text&field=all&page=1`) |
| `GET` | `/api/jobs/{job_id}` | Single job by `job_id` (includes `_version`) |
| `PUT` | `/api/jobs/{job_id}` | Partial update; requires `expected_version`; 409 on conflict; 403 if read-only |
| `GET` | `/api/jobs/{job_id}/audit` | Change history for a job |

### Error handling (`core/errors.py`)
- `AppError` hierarchy → `NotFoundError (404)`, `ConflictError (409)`, `ValidationError (422)`, `ReadOnlyError (403)`, `DatabaseUnavailableError (503)`
- Single exception handler returns a consistent body: `{ "error": { "code", "message", "request_id" } }`
- Every request gets an `X-Request-ID` (echoed in logs and error body)

---

## Frontend Features

### Dynamic Schema Flow
1. On app load, call `GET /api/schema`
2. Result drives: table column headers, search field dropdown, edit form fields
3. `job_id` is always pinned as the first column

### JobTable
- shadcn `Table` with dynamic columns from schema
- Pagination controls (page size 20/50/100)
- Click row → opens `JobDetailDrawer`
- Explicit **loading / error / empty** states (skeleton, retry button, "no jobs")
- Row virtualization for large pages (e.g. `@tanstack/react-virtual`)

### SearchBar
- Free-text input (searches all fields via backend `$regex`)
- Field dropdown (limit search to one specific key)
- **Debounced** (~300ms) to avoid hammering the backend
- Reflect `q`/`field`/`page` in URL query params (shareable links for ops handoff)

### JobDetailDrawer
- Two tabs: **Formatted** (key-value pairs) and **Raw JSON** (`RawJsonView`)
- Edit button → opens `EditJobForm` inline (hidden when `READ_ONLY` / server returns 403)

### EditJobForm
- Fields dynamically generated from schema keys
- `job_id` field is read-only
- Carries the document's `_version`; sends it as `expected_version` in the `PUT`
- On **409 Conflict** → show "this job changed since you opened it", offer reload
- Optimistic update with rollback on failure; success/error toasts
- Confirmation dialog before writing to the live collection

### Data layer
- Use **TanStack Query** for fetching/caching/invalidation (jobs, schema, audit)
- Central error handling on the typed `api.ts` client (maps the `{error:{code,message}}` body to UI)

---

## Configuration

**`backend/.env`** (only `.env.example` is committed; real secrets stay out of git via `.gitignore`)
```
MONGODB_URI=mongodb://localhost:27017      # may contain credentials — never commit
DB_NAME=jobs
COLLECTION_NAME=jobs
AUDIT_COLLECTION_NAME=job_audit
READ_ONLY=true                             # safety: edits OFF by default
SCHEMA_SAMPLE_SIZE=200
SCHEMA_MAX_DEPTH=2
MAX_PAGE_SIZE=100
ENABLE_TEXT_INDEX=false
ACTOR_HEADER=X-Actor                       # populated by intranet SSO proxy
CORS_ALLOW_ORIGINS=http://localhost:5173   # explicit allowlist, no "*"
MONGO_SERVER_SELECTION_TIMEOUT_MS=3000
MONGO_MAX_POOL_SIZE=20
LOG_LEVEL=INFO
```

**`frontend/.env`**
```
VITE_API_BASE_URL=http://localhost:8000
```

Vite dev server proxies `/api` → `http://localhost:8000` to avoid CORS in dev.
In production the backend CORS is restricted to `CORS_ALLOW_ORIGINS` (never `*`).

---

## Deployment
- `backend/Dockerfile` (uvicorn/gunicorn) and a frontend build (static, served by nginx or any static host)
- `docker-compose.yml` brings up mongo + backend + frontend for a prod-like local run
- `.gitignore` excludes `.env`, `node_modules`, `__pycache__`, build output

## Verification

### Automated (must pass before "done")
1. `cd backend && pip install -r requirements.txt && pytest`
   - guards: regex escaping, `$`/dotted-key rejection, forbidden-key stripping
   - service: read-only blocks writes; version mismatch → conflict; audit recorded on update
   - api: 404 unknown job, 409 stale version, 403 when read-only, 422 bad patch
2. `cd frontend && npm install && npm run build` (typecheck + production build clean)

### Manual smoke test
3. `uvicorn app.main:app --reload`; `GET /api/health/ready` returns ok, `/live` ok
4. `GET /api/schema` reflects actual collection docs (incl. keys only in later docs, via `$sample`)
5. `npm run dev`; table loads, columns match schema, loading/empty/error states render
6. Search filters correctly; a `$regex`-special input (e.g. `.*`) is treated literally
7. Set `READ_ONLY=false`, edit a field → change persists, `_version` increments, audit row written
8. Two tabs editing the same job → second save gets a 409 conflict prompt
9. `GET /api/jobs/{job_id}/audit` shows the change history
10. Raw JSON tab shows full document

---

## Out of scope (documented as future work in README)
- Full authentication / RBAC (relies on trusted network + SSO proxy header for `actor`)
- Cursor/range-based deep pagination (current `skip/limit` is fine at expected scale)
- Soft-delete / job deletion (not requested)
- Metrics/tracing backend (structured logs only for now)
