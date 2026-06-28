# Fallback Auth Design — Job Operation Board

**Date:** 2026-06-28  
**Status:** Approved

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

`ADMIN_USERNAME`, `ADMIN_PASSWORD_HASH`, and `JWT_SECRET` are required when `FALLBACK_AUTH_ENABLED=true`; the app refuses to start if they are missing.

### New routes

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/auth/login` | Verify credentials; set `job_board_token` httpOnly cookie on success |
| `POST` | `/api/auth/logout` | Clear `job_board_token` cookie |
| `GET` | `/api/auth/me` | Return `{ actor: string }` for the current session |

### Auth middleware (applied to all existing routes)

Priority order:

1. `X-Actor` header present → trust it (SSO proxy mode, behaviour unchanged)
2. `job_board_token` cookie valid → decode JWT, use `sub` claim as actor
3. Neither → `401 Unauthorized`

When `FALLBACK_AUTH_ENABLED=false`, step 2 is skipped entirely.

### Security

- **Password hashing:** `passlib[bcrypt]` — `bcrypt.verify(plain, hash)`
- **JWT:** `python-jose[cryptography]`, HS256, expiry = `JWT_TTL_HOURS`
- **Cookie flags:** `httpOnly=True`, `secure=True`, `samesite="strict"`
- **Rate limiting:** `slowapi` — 5 requests / minute / IP on `POST /api/auth/login`
- **No token refresh:** short TTL (8 h) is acceptable for an ops tool

### New files

- `app/routers/auth.py` — login / logout / me endpoints
- `app/core/jwt.py` — `create_token(actor)` and `decode_token(token)` helpers

### Changed files

- `app/core/config.py` — add 5 new settings; startup validation when enabled
- `app/dependencies.py` — update `get_actor()` dependency to check cookie before falling back to header
- `app/main.py` — register `auth` router; register slowapi limiter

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

### When `FALLBACK_AUTH_ENABLED=false`

`GET /api/auth/me` derives the actor from the `X-Actor` header and always returns a valid actor (because SSO proxy sets it). `isAuthenticated` is always `true`. `LoginPage` never renders. Frontend behaviour is identical to today.

---

## Dependency additions

| Package | Side | Purpose |
|---|---|---|
| `passlib[bcrypt]` | backend | password hashing |
| `python-jose[cryptography]` | backend | JWT creation/validation |
| `slowapi` | backend | login rate limiting |

No new frontend dependencies.

---

## Out of scope

- Generating `ADMIN_PASSWORD_HASH` is a one-time manual step: `python -c "from passlib.hash import bcrypt; print(bcrypt.hash('your-password'))"`. Document in README, not automated.
