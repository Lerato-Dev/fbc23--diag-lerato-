# ADR-004: Argon2id passwords and JWT access tokens

**Status:** accepted

## Context
FR-1 requires hashed passwords; FR-2 requires a token on sign-in; every task endpoint needs a valid token. Week 2 had no authentication.

## Decision
- **Argon2id** via `argon2-cffi` with library defaults (RFC 9106 parameters). It is the first recommendation of the OWASP Password Storage Cheat Sheet. `passlib` was rejected: unmaintained and incompatible with current `bcrypt` releases. bcrypt was not chosen because it silently ignores bytes beyond 72.
- Passwords: 8–128 characters (minimum from the brief; maximum stops very long inputs being used to waste CPU on hashing).
- **JWT (HS256)** via `PyJWT`, signed with `JWT_SECRET` (≥ 32 chars, validated at startup). Claims: `sub` (user id), `iat`, `exp` (default 60 minutes). Decoding pins the algorithm list, so a token claiming `alg: none` is rejected.
- Tokens are sent as `Authorization: Bearer <token>`. `HTTPBearer(auto_error=False)` reads the header and our dependency raises our own 401, so the error shape stays consistent and includes `WWW-Authenticate: Bearer`.
- Login returns the **same 401 message** for unknown email and wrong password, and hashes the attempted password even when the email is unknown, so neither the message nor the response time reveals which emails are registered.
- Emails are lower-cased at the edge, so case variants cannot create duplicate accounts.
- Another user's task returns **404, not 403**, so a user cannot discover which task ids exist.

## Consequences
- + Stateless: no session table; any API instance can verify a token.
- − A token cannot be revoked before it expires (no logout). Acceptable for the fixed scope; refresh tokens and revocation are on the out-of-scope list.
- − Deleting a user invalidates their tokens only because `get_user_from_token` re-checks the user exists on every request (one indexed lookup).
