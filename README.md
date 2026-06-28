# Mongo Job Operation Board

An internal ops tool to **browse, search, and (optionally) edit** jobs stored in a
MongoDB `jobs` collection. Jobs have a **dynamic schema** — only `job_id` is
guaranteed — so the UI columns, search fields, and edit form are all derived at
runtime by sampling the live collection.

> Intended for a **trusted internal network** (intranet / VPN). Heavy auth / RBAC is
> out of scope; the acting user is taken from an SSO-proxy header. Because this tool
> can edit the live `jobs` collection, the following are treated as **required**:
> audit logging, optimistic concurrency, regex-escaping + NoSQL-injection guards,
> consistent error handling, structured logging, and a read-only safety switch
> (**edits default OFF**).

## Stack
- **Backend**: Python · FastAPI · Motor (async MongoDB) · Pydantic — object-oriented
  (repository → service → router layering).
- **Frontend**: Vite · React · TypeScript · Tailwind · TanStack Query · TanStack Virtual.
- **Deploy**: Docker Compose (mongo + backend + frontend).

## Layout
```
backend/   FastAPI app (app/), tests/, Dockerfile
frontend/  Vite React app (src/), Dockerfile + nginx.conf
docker-compose.yml
```

## Backend — run & test
```bash
cd backend
cp .env.example .env            # edit MONGODB_URI etc.
python -m venv .venv && source .venv/bin/activate   # (or: uv venv .venv)
pip install -r requirements.txt
pytest                          # unit + integration tests (in-memory Mongo)
uvicorn app.main:app --reload   # http://localhost:8000
```

Key safety settings in `.env`:
- `READ_ONLY=true` — edits are blocked (returns 403) until explicitly disabled.
- `SCHEMA_SAMPLE_SIZE` / `SCHEMA_MAX_DEPTH` — controls `$sample`-based schema discovery.
- `MAX_PAGE_SIZE` — server clamps page size.
- `CORS_ALLOW_ORIGINS` — explicit allowlist (never `*`).
- `ACTOR_HEADER` — header the SSO proxy uses to identify the user (audit `actor`).

### Auth: SSO header, with an optional password fallback
Every `/api/jobs` route is gated. The acting user is resolved as:
**`X-Actor` header (SSO proxy) → `job_board_token` login cookie (fallback only) → `401`.**
`/api/auth/*` and `/api/health/*` are exempt. With `FALLBACK_AUTH_ENABLED=false`
(default) only the SSO header is accepted — a request with neither header nor a
valid cookie is rejected, so local `uvicorn --reload` needs an `X-Actor` header.

To enable username/password login when SSO is unavailable, set in `.env`:
- `FALLBACK_AUTH_ENABLED=true`
- `ADMIN_USERNAME` / `ADMIN_PASSWORD_HASH` / `JWT_SECRET` (all required when enabled;
  the app refuses to start otherwise)
- `JWT_TTL_HOURS` (default `8`), `COOKIE_SECURE` (default `true`; set `false` only
  for plain-HTTP local/intranet testing)

Generate the bcrypt password hash once (never store plaintext):
```bash
python -c "import bcrypt; print(bcrypt.hashpw(b'your-password', bcrypt.gensalt()).decode())"
```
Login is rate-limited to 5 requests/minute/IP.

## Frontend — run & build
```bash
cd frontend
cp .env.example .env
npm install
npm run dev      # http://localhost:5173 (proxies /api → backend:8000)
npm run build    # typecheck + production build into dist/
```

## Docker (prod-like)
```bash
docker compose up --build
# frontend: http://localhost:8080   backend: http://localhost:8000
```

## API
| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/health/live` | Liveness |
| GET | `/api/health/ready` | Readiness (MongoDB ping; 503 if down) |
| POST | `/api/auth/login` | Password fallback: verify creds, set httpOnly cookie (rate-limited) |
| POST | `/api/auth/logout` | Clear the login cookie |
| GET | `/api/auth/me` | Current actor (`{ "actor": "…" }`); 401 if unauthenticated |
| GET | `/api/schema` | Dynamic key list from `$sample` docs |
| GET | `/api/jobs?page=&page_size=` | Paginated job list |
| GET | `/api/jobs/search?q=&field=&page=` | Search (regex, escaped) |
| GET | `/api/jobs/{job_id}` | Single job (includes `_version`) |
| PUT | `/api/jobs/{job_id}` | Partial update; needs `expected_version`; 409 on conflict; 403 read-only |
| GET | `/api/jobs/{job_id}/audit` | Change history |

All errors share one shape: `{ "error": { "code", "message", "request_id" } }`, and
every response carries an `X-Request-ID`.

### Concurrency model
Each document carries a `_version`. Updates run as
`find_one_and_update({job_id, _version: expected}, {$set: patch, $inc:{_version:1}})`,
so a stale edit (someone else saved first) matches nothing → **409 Conflict**, which
the UI surfaces with a reload prompt. This prevents silent lost updates.

### Search safety
User input is `re.escape`-d before entering a `$regex`, so metacharacters like `.*`
are matched **literally** (no ReDoS, no accidental match-all). Update patches are
rejected if they contain `$`/dotted keys or keys outside the sampled schema, and
`_id` / `job_id` / `_version` can never be written.

## Out of scope (future work)
- Multi-user accounts / RBAC (single shared admin credential for the fallback;
  primary identity still comes from the SSO proxy header).
- Cursor/range-based deep pagination (`skip/limit` is fine at current scale).
- Soft-delete / job deletion.
- Metrics/tracing backend (structured JSON logs only for now).
