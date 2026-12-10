# Decision records

Short records of the choices made this week: the context, the decision, and what it costs.

| # | Decision |
|---|---|
| [001](ADR-001-docker-compose.md) | Run the API and PostgreSQL with Docker Compose; healthcheck-gated startup |
| [002](ADR-002-postgresql-named-volume.md) | PostgreSQL 17 with a named volume; database port not published |
| [003](ADR-003-sqlalchemy-alembic.md) | SQLAlchemy 2.0 (sync) for data access, Alembic for migrations run on every start |
| [004](ADR-004-auth-argon2-jwt.md) | Argon2id password hashing and short-lived HS256 JWT access tokens |
| [005](ADR-005-layers-and-di.md) | Routes → services → repositories, wired with FastAPI `Depends` and Protocols |
| [006](ADR-006-error-contract.md) | One JSON error shape; validation errors are 400, not FastAPI's default 422 |
| [007](ADR-007-testing-with-fakes.md) | Service tests with in-memory fakes; pytest shipped in the image |
| [008](ADR-008-clock-and-today.md) | "Today" is the UTC date, read only in `app/clock.py` and passed into services as a dependency |
| [009](ADR-009-cursor-pagination.md) | `GET /api/tasks` pages with a cursor (last task's due date + id) instead of `offset`; `total` kept |
