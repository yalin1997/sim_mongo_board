# Fallback Auth Design — Job Operation Board

**Date:** 2026-06-28  
**Status:** Approved — implementation decisions locked 2026-06-29

## Decisions (2026-06-29)

After reviewing the draft against the current codebase, two forks were decided
by the owner; the rest of the document is updated to match.

1. **Gate mechanism — gate ALL routes, always.** A router-level dependency
   guards every `jobs` route (reads *and* writes), not just `get_actor` on the
   single write route. Resolution order: `X-Actor` header → `job_board_token`
   cookie (only when fallback enabled) → else `401`. **This applies even when
   `FALLBACK_AUTH_ENABLED=false`**: a request with no `X-Actor` and no valid
   token is rejected. ⚠ This changes today's behaviour (reads are currently
   unauthenticated) and means local `uvicorn --reload` without an SSO proxy now
   returns `401` unless an `X-Actor` header is sent or fallback login is used.
   `/api/auth/*` and `/api/health/*` are exempt from the gate.
2. **Auth libraries — `PyJWT` + `bcrypt` (direct), not `python-jose` +
   `passlib`.** Avoids the `passlib` × `bcrypt 4.x` version-read breakage and
   `python-jose`'s maintenance/CVE concerns.

Connected adjustments folded in as a consequence (see sections below):

- `src/lib/api.ts` must send `credentials: "include"` so the httpOnly cookie is
  stored on login and sent on every subsequent request (required once the API is
  served cross-origin).
- `tests/conftest.py` must send a default `X-Actor` header from the test client;
  otherwise the now-gated read endpoints return `401` and the existing suite breaks.
- Cookie `secure` flag becomes configurable (`COOKIE_SECURE`, default `true`) so
  HTTP intranet/local access still works.
- Tests are part of scope: login success/failure, rate limiting, the gate
  (incl. fallback-disabled `401`), startup validation.

## Background

The Job Operation Board is deployed as an independent K8S service. Primary auth is SSO via the `X-Actor` header injected by the infrastructure proxy. This design adds a username/password fallback for situations where SSO is unavailable. The fallback is disabled by default and must be explicitly enabled.

## Goals

- Admin can log in with username/password when SSO is unavailable
- Existing SSO flow is completely unaffected when `FALLBACK_AUTH_ENABLED=false`
- Credentials are never stored in plaintext
- Login endpoint is rate-limited to prevent brute-force

## Non-Goals

- Multi-user accounts (single shared admin credential only)
- Token refresh / remember-me sessions
- OAuth or third-party identity providers

---

## Backend Design

### New environment variables

| Variable | Default | Description |
|---|---|---|
| `FALLBACK_AUTH_ENABLED` | `false` | Must be `true` to enable password login |
| `ADMIN_USERNAME` | — | Login username |
| `ADMIN_PASSWORD_HASH` | — | bcrypt hash of the password (never plaintext) |
| `JWT_SECRET` | — | Secret for signing JWT tokens |
| `JWT_TTL_HOURS` | `8` | Token expiry in hours |
| `COOKIE_SECURE` | `true` | `Secure` flag on the cookie; set `false` only for HTTP local/intranet testing |

`ADMIN_USERNAME`, `ADMIN_PASSWORD_HASH`, and `JWT_SECRET` are required when `FALLBACK_AUTH_ENABLED=true`; the app refuses to start if they are missing.

### New routes

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/auth/login` | Verify credentials; set `job_board_token` httpOnly cookie on success |
| `POST` | `/api/auth/logout` | Clear `job_board_token` cookie |
| `GET` | `/api/auth/me` | Return `{ actor: string }` for the current session |

### Auth gate (router-level dependency on the `jobs` router — reads AND writes)

Implemented as a `resolve_actor` dependency attached to the `jobs` router via
`dependencies=[Depends(resolve_actor)]`, so **every** job route is gated, not
just the write route. FastAPI caches the dependency per-request, so
`update_job` still injects the resolved `actor` value for the audit log without
re-running it.

Priority order:

1. `X-Actor` header present → trust it (SSO proxy mode, behaviour unchanged)
2. `job_board_token` cookie valid → decode JWT, use `sub` claim as actor
   *(only when `FALLBACK_AUTH_ENABLED=true`)*
3. Neither → `401 Unauthorized`

When `FALLBACK_AUTH_ENABLED=false`, step 2 is skipped — so a request with no
`X-Actor` header is rejected with `401`. This is the locked decision (gate
always on); it changes today's behaviour where reads are unauthenticated and
the actor falls back to `"unknown"`.

**Exempt from the gate:** `/api/auth/*` (login must be reachable
unauthenticated) and `/api/health/*` (K8S liveness/readiness probes send
neither header nor cookie). These are separate routers and simply do not carry
the dependency.

### Security

- **Password hashing:** `bcrypt` (direct) — `bcrypt.checkpw(plain.encode(), hash.encode())`
- **JWT:** `PyJWT`, HS256, expiry = `JWT_TTL_HOURS` (`exp` claim)
- **Cookie flags:** `httpOnly=True`, `secure=COOKIE_SECURE` (default `True`), `samesite="strict"`
- **Rate limiting:** `slowapi` — 5 requests / minute / IP on `POST /api/auth/login`.
  Note: behind a proxy the key is the proxy IP unless derived from
  `X-Forwarded-For`; acceptable for a fallback path, revisit if it matters.
- **No token refresh:** short TTL (8 h) is acceptable for an ops tool

### New files

- `app/routers/auth.py` — login / logout / me endpoints
- `app/core/jwt.py` — `create_token(actor)` and `decode_token(token)` helpers (PyJWT)

### Changed files

- `app/core/config.py` — add 6 new settings (incl. `COOKIE_SECURE`); startup validation when enabled
- `app/dependencies.py` — replace `get_actor()` with `resolve_actor()`: `X-Actor` → cookie (if enabled) → `401`
- `app/main.py` — register `auth` router; attach `resolve_actor` to the `jobs` router; register slowapi limiter + handler
- `tests/conftest.py` — send a default `X-Actor` header from the test client so gated read routes don't `401`

---

## Frontend Design

### New hook — `src/hooks/useAuth.ts`

Calls `GET /api/auth/me` via TanStack Query. Returns `{ actor: string | null, isAuthenticated: boolean, isLoading: boolean }`. Cached; does not re-fetch on every render.

### New component — `src/components/LoginPage.tsx`

Full-screen centered login form using existing `Button` and `primitives` UI components. Contains: username input, password input, submit button, inline error message (wrong credentials / rate limited).

Calls `POST /api/auth/login`. On success, invalidates the `useAuth` query to trigger re-render.

### Change to `App.tsx`

```tsx
const { isAuthenticated, isLoading } = useAuth();

if (isLoading) return <LoadingSpinner />;
if (!isAuthenticated) return <LoginPage />;
return <existing app JSX unchanged />;
```

No router is introduced. Conditional rendering is sufficient.

### Change to `src/lib/api.ts`

`request()` must pass `credentials: "include"` on every fetch. Without it the
browser will not store the `Set-Cookie` from `/api/auth/login` nor send the
cookie on later requests once the API is served from a different origin (dev
works via the Vite proxy as same-origin, but prod with `VITE_API_BASE_URL`
would silently fail to authenticate). New `login` / `logout` / `me` wrappers are
added here too.

### When `FALLBACK_AUTH_ENABLED=false`

`GET /api/auth/me` derives the actor from the `X-Actor` header and always returns a valid actor (because SSO proxy sets it). `isAuthenticated` is always `true`. `LoginPage` never renders. Frontend behaviour is identical to today.

---

## Dependency additions

| Package | Side | Purpose |
|---|---|---|
| `bcrypt` | backend | password hashing (direct, no passlib) |
| `PyJWT` | backend | JWT creation/validation |
| `slowapi` | backend | login rate limiting |

No new frontend dependencies.

---

## Out of scope

- Generating `ADMIN_PASSWORD_HASH` is a one-time manual step: `python -c "import bcrypt; print(bcrypt.hashpw(b'your-password', bcrypt.gensalt()).decode())"`. Document in README, not automated.
