# Week 3 Pt 1: plan, schedule and cut list

## Goal

By **Wednesday 11:00**, a reviewer can clone the repository on a clean machine,
run `cp .env.example .env` and `docker compose up --build`, and get a working,
documented, tested Task API (FastAPI + PostgreSQL) that I can explain without an
AI tool open.

## Hard requirements (the gate: never cut)

| # | Requirement | Where it is met |
|---|---|---|
| H1 | Docker: `Dockerfile` for the API + `docker-compose.yml` running API and DB together; nothing but Docker needed | `api/Dockerfile`, `docker-compose.yml` |
| H2 | PostgreSQL only; schema by migrations; data in a named volume | `postgres:17-alpine`, `alembic/versions/0001_*`, volume `pgdata` |
| H3 | Python with FastAPI | `api/app/` |

## Work breakdown

| Step | Output | Done when |
|---|---|---|
| 1 | Project skeleton, `.gitignore`, `.env.example`, compose with `db` only | `docker compose up db` is healthy |
| 2 | Settings, engine, ORM models, Alembic migration 0001 | `alembic upgrade head` builds the schema on an empty DB |
| 3 | Dockerfile + entrypoint (migrate, then uvicorn); `api` in compose with `depends_on: service_healthy` | `GET /api/health` → 200 from a fresh clone |
| 4 | Error handlers (400/401/404/409/503/500) + request-logging middleware | Unknown route and bad JSON return JSON errors; every request logged |
| 5 | Auth: schemas, Argon2 hasher, JWT service, `UserRepository`, `AuthService`, routes | FR-1, FR-2 pass in Postman |
| 6 | Tasks: schemas, `TaskRepository`, `TaskService` (FR-8), `get_current_user`, routes | FR-3…FR-8 pass in Postman |
| 7 | Service tests with fakes (pytest) | ≥ 6 tests green, run with `docker compose exec api pytest` |
| 8 | Seed script | 2 users + tasks after a fresh start |
| 9 | Postman collection | Every endpoint: success + ≥ 1 failure, whole run green |
| 10 | Docs: README, architecture, mapping table, traceability, ADRs, AI log | A reviewer can follow the README alone |
| 11 | Clean-machine rehearsal: `docker compose down -v`, fresh clone, two commands, run Postman | Everything passes with no manual step |

## Schedule

| Day | Morning | Afternoon | Stand-up at 09:00 next day reports |
|---|---|---|---|
| **Mon** | Steps 1–3 (Docker + Postgres + migrations, the gate first) | Step 4, start step 5 | Gate met? auth progress |
| **Tue** | Finish 5, step 6 | Steps 7–9 | All FRs passing? tests count |
| **Wed** | Step 10–11 (docs + clean-clone rehearsal), merge final PR | **11:00 deadline** | — |

At least three commits per day, on feature branches merged to `main` through
pull requests (suggested branches: `feat/docker-db`, `feat/auth`, `feat/tasks`,
`test/services`, `docs/week3`).

## Cut list (drop in this order if behind)

Nothing here is a hard requirement or a numbered FR/NFR, so cutting it never breaks the gate.

1. Extra polish in the docs (diagrams beyond the request flow and container view).
2. Schema-level tests (`tests/test_schemas.py`); the six required service tests stay.
3. Automatic seeding on startup (`SEED_ON_STARTUP`); keep the manual `python -m scripts.seed`.
4. Constant-time login for unknown emails (the dummy hash in `AuthService.login`).
5. Extra Postman cases beyond one failure per endpoint (second-user isolation checks).
6. OpenAPI `responses=` annotations on routes (docs still generate without them).

**Never cut:** Docker, PostgreSQL, FastAPI, migrations, any FR-1…FR-9, 401 on
protected routes, ownership checks, safe 500s, request logging, seed script,
env-based config, ≥ 6 service tests, Postman success + failure per endpoint, AI log.

## Out of scope (fixed scope: no credit, costs time)

Front end, refresh tokens, password reset, roles/admin, pagination, task sharing,
email verification, rate limiting, HTTPS termination, CI pipeline.
