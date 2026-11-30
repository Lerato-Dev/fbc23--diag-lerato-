# ADR-006: Error contract

**Status:** accepted

## Context
The spec requires 400 "with a message per invalid field", specific 401/404/409/503 cases, and that no internal error detail reaches the client. FastAPI's defaults differ: validation errors are **422** with a list of objects, and HTTP errors use `{"detail": ...}`.

## Decision
- One JSON shape for every error, close to Week 2's: `{"success": false, "message": "...", "errors": {"field": "message"}}`. `errors` only on validation failures.
- Services and repositories raise **domain errors** (`app/errors.py`) that know nothing about HTTP. `app/api/error_handlers.py` maps them: `AuthenticationError` → 401, `NotFoundError` → 404, `ConflictError` → 409, `DatabaseUnavailableError` → 503.
- `RequestValidationError` → **400**; each error's location (`body.title`, `query.status`, `path.task_id`) becomes the field key. Malformed JSON → 400 "Request body is not valid JSON."
- Unknown URL → JSON 404 "Endpoint not found." (not Starlette's plain text).
- Any other exception → 500 "An unexpected error occurred. Please try again later."; the traceback is written with `logger.exception`. Verified by forcing a fault whose message contained the word SECRET: it appeared in the log and not in the response.
- Request bodies use `extra="forbid"`: unknown fields are a 400, so typos like `"titel"` are caught instead of silently ignored.

## Consequences
- + Clients handle one shape; reviewers can see the mapping in one file.
- − Deviates from FastAPI's 422 convention; documented here and in the OpenAPI `responses`.
