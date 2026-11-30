# ADR-007: Testing strategy

**Status:** accepted

## Context
The brief requires at least six automated pytest tests on the service layer using fakes instead of the database, plus a Postman collection covering every endpoint's success and at least one failure.

## Decision
- **Fakes, not mocks.** `tests/fakes.py` contains small working in-memory repositories (a dict plus the same sort order as the SQL) and a readable fake hasher (`"hashed::<pw>"`). Tests assert on outcomes ("Bob's task is still titled Bob's"), not on which methods were called, so they survive refactoring.
- The real `JwtTokenService` is used in auth tests: it is pure code, so faking it would only hide bugs.
- 30 tests: 13 `TaskService`, 9 `AuthService` (including garbage/wrong-signature/expired tokens), 8 schema/edge-validation.
- `pytest` is included in the runtime image so tests run with Docker only: `docker compose exec api pytest`. A separate dev image was considered and rejected as extra complexity for a ~1 MB difference.
- **Postman** (`postman/task-api.postman_collection.json`): 31 requests run in order, chaining `token`, `taskId` through collection variables. A fresh email per run makes it repeatable. A second user proves ownership isolation.

## Consequences
- + Service tests run in well under a second with no database.
- − Fakes don't prove the SQL is right (e.g. `NULLS LAST`); the Postman run against the real PostgreSQL covers that.
