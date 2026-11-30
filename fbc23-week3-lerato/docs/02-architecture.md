# Architecture: how every component is connected

This document follows a request from the outside in: first the containers, then
the startup sequence, then the layers inside the API, then every file and what
it talks to, and finally the full path of real requests. Diagrams are Mermaid,
which GitHub renders.

---

## 1. The system at a glance (containers)

```mermaid
flowchart LR
    client["Postman / any HTTP client<br/>(your machine)"]
    subgraph compose["docker compose (private network)"]
        api["<b>api</b> container<br/>python:3.13-slim<br/>uvicorn + FastAPI :8000"]
        db[("<b>db</b> container<br/>postgres:17-alpine :5432")]
        vol[["named volume<br/><b>pgdata</b>"]]
    end
    envfile[".env<br/>(not committed)"]

    client -- "HTTP localhost:${API_PORT}" --> api
    api -- "SQL over TCP, hostname <b>db</b>" --> db
    db -- "stores files in" --> vol
    envfile -. "values substituted by Compose" .-> compose
```

| Piece | Defined in | Connected to | How |
|---|---|---|---|
| `.env` | copied from `.env.example` | `docker-compose.yml` | Compose replaces `${POSTGRES_USER}` etc. with the values in `.env` |
| `db` container | `docker-compose.yml` | `pgdata` volume, `api` container | Data directory is mounted on the volume; the API reaches it at hostname `db` port `5432` on Compose's private network. The database port is **not** published to your machine. |
| `pgdata` volume | `docker-compose.yml` (`volumes:`) | `db` | Survives `docker compose down` and rebuilds. Deleted only by `docker compose down -v`. |
| `api` container | `api/Dockerfile` | `db`, your machine | Waits for `db` to be *healthy* (`depends_on: condition: service_healthy`), then its port 8000 is published as `localhost:${API_PORT}` |
| Healthcheck | `docker-compose.yml` → `db.healthcheck` | `api.depends_on` | `pg_isready` must succeed before the API container starts, so migrations never run against a database that is still booting |

---

## 2. Startup sequence

What happens after `docker compose up --build`:

```mermaid
sequenceDiagram
    autonumber
    participant DC as docker compose
    participant DB as db (PostgreSQL)
    participant EP as api: docker-entrypoint.sh
    participant AL as Alembic
    participant SD as scripts/seed.py
    participant UV as uvicorn
    participant APP as app/main.py create_app()

    DC->>DC: read .env, build api image from api/Dockerfile
    DC->>DB: start container, mount pgdata
    loop every 5s until healthy
        DC->>DB: pg_isready
    end
    DC->>EP: start api container (db is healthy)
    EP->>AL: alembic upgrade head
    AL->>DB: create alembic_version; apply 0001 if not yet applied
    alt SEED_ON_STARTUP=true
        EP->>SD: python -m scripts.seed
        SD->>DB: create 2 demo users + tasks (skips users that exist)
    end
    EP->>UV: exec uvicorn app.main:app
    UV->>APP: import app.main → create_app()
    APP->>APP: 1 Settings from env · 2 logging · 3 engine, hasher, token service<br/>4 FastAPI() · 5 middleware · 6 error handlers · 7 routers
    UV-->>DC: listening on 0.0.0.0:8000
```

If any step fails (bad `DATABASE_URL`, `JWT_SECRET` too short, a broken migration),
`set -e` in the entrypoint or Pydantic's settings validation stops the container
before it accepts a single request. Same principle as Week 2, where importing
`config/database.ts` at startup made a database problem stop the API early.

---

## 3. Layers inside the API

```mermaid
flowchart TB
    subgraph edge["HTTP edge"]
        MW["middleware.py<br/>log_requests"]
        RT["routes/*.py<br/>health · auth · tasks"]
        SC["schemas/*.py<br/>Pydantic validation"]
        EH["error_handlers.py"]
        DEP["dependencies.py<br/>Depends() wiring"]
    end
    subgraph business["Business rules"]
        SV["services/*.py<br/>AuthService · TaskService · HealthService"]
        IF["services/interfaces.py<br/>Protocols"]
        ER["errors.py<br/>domain errors"]
    end
    subgraph data["Data access (only place with SQL)"]
        RP["repositories/*.py"]
        MD["db/models.py<br/>ORM classes"]
        SS["db/session.py<br/>engine + sessions"]
    end
    SEC["security/<br/>passwords.py (Argon2) · tokens.py (JWT)"]
    PG[("PostgreSQL")]

    MW --> RT
    SC -. "validates body/query/path<br/>before route runs" .-> RT
    RT -- "calls" --> SV
    DEP -- "builds & injects" --> SV
    DEP -- "builds" --> RP
    DEP -- "reads from app.state" --> SEC
    SV -- "depends on contracts in" --> IF
    RP -. "satisfies" .-> IF
    SEC -. "satisfies" .-> IF
    SV -- "raises" --> ER
    RP -- "raises" --> ER
    ER -. "caught by" .-> EH
    RP --> MD
    RP --> SS
    SS --> PG
```

**The rules the layers follow**

1. **Routes** only translate HTTP ↔ Python: read the validated input, call one service method, set the status code / `Location` header. No business rules, no SQL.
2. **Services** hold the business rules (FR-8, ownership, "same message for wrong email or password"). They know nothing about HTTP or SQLAlchemy. They receive their collaborators through the constructor.
3. **Repositories** are the only code that builds queries or touches a `Session`. Every task query includes `user_id`.
4. **Errors flow upwards as exceptions.** A service raises `NotFoundError`; it does not know that becomes a 404. `error_handlers.py` is the single place that maps error types to status codes.

---

## 4. Every file and what it is connected to

### Entry point and configuration

| File | Role | Uses | Used by |
|---|---|---|---|
| `api/docker-entrypoint.sh` | Container start script: migrate → (seed) → `exec uvicorn` | Alembic, `scripts/seed.py`, uvicorn | `Dockerfile` `ENTRYPOINT` |
| `api/app/main.py` | `create_app()`: the startup sequence; module-level `app` is what uvicorn serves | `config`, `logging_config`, `db/session`, `security/*`, `api/middleware`, `api/error_handlers`, `api/routes/*` | uvicorn (`app.main:app`) |
| `api/app/config.py` | `Settings` read from environment variables, validated by Pydantic; `get_settings()` caches it | pydantic-settings | `main.py`, `scripts/seed.py` |
| `api/app/logging_config.py` | Log format and level → stdout | `logging` | `main.py`, `seed.py` |

### HTTP edge (`app/api/`)

| File | Role | Uses | Used by |
|---|---|---|---|
| `middleware.py` | `log_requests`: times each request and logs `METHOD path status duration` | — | registered in `main.py` with `app.middleware("http")` |
| `routes/health.py` | `GET /api/health` (FR-9) | `HealthServiceDep` | `main.py` `include_router` |
| `routes/auth.py` | `POST /api/auth/register` (FR-1), `POST /api/auth/login` (FR-2) | `AuthServiceDep`, `schemas/auth.py` | `main.py` |
| `routes/tasks.py` | `POST/GET /api/tasks`, `GET/PATCH/DELETE /api/tasks/{id}` (FR-3…FR-7) | `CurrentUser`, `TaskServiceDep`, `schemas/task.py` | `main.py` |
| `dependencies.py` | The DI graph: builds Session → repositories → services per request; `get_current_user` guards protected routes | `repositories/*`, `services/*`, `app.state` | the `Annotated[..., Depends(...)]` parameters of every route |
| `error_handlers.py` | Maps `AppError` subclasses → 401/404/409/503; `RequestValidationError` → 400 with per-field messages; unknown routes → JSON 404; anything else → safe 500 + logged traceback | `errors.py` | `register_error_handlers(app)` in `main.py` |

### Validation (`app/schemas/`)

| File | Role | Used by |
|---|---|---|
| `schemas/auth.py` | `RegisterRequest` (valid email, password ≥ 8), `LoginRequest`, `UserResponse` (no password field), `TokenResponse` | `routes/auth.py`, `AuthService`, `seed.py` |
| `schemas/task.py` | `TaskCreate` (title 1–100 after trimming, optional description/due date, status default `todo`), `TaskUpdate` (all optional, at least one, title/status not null), `TaskResponse` | `routes/tasks.py`, `TaskService`, `seed.py` |
| `schemas/common.py` | `ErrorResponse`, `HealthResponse` (shapes for the OpenAPI docs) | routes |

### Business rules (`app/services/`, `app/errors.py`, `app/domain.py`)

| File | Role | Depends on (injected) |
|---|---|---|
| `services/auth_service.py` | Register (duplicate check, hash), login (one error for every failure, constant-ish timing), resolve token → user | `UserRepositoryProtocol`, `PasswordHasher`, `TokenService` |
| `services/task_service.py` | List/get/create/update/delete scoped to the user; FR-8 rule in `update_task` | `TaskRepositoryProtocol` |
| `services/health_service.py` | Asks the repository to ping the DB | `HealthRepositoryProtocol` |
| `services/interfaces.py` | `Protocol` contracts. The real classes and the test fakes both satisfy them | — |
| `errors.py` | `AuthenticationError`, `InvalidCredentialsError`, `NotFoundError`, `ConflictError`, `EmailAlreadyRegisteredError`, `InvalidStatusTransitionError`, `DatabaseUnavailableError` | — |
| `domain.py` | `TaskStatus` enum (`todo`, `in_progress`, `done`) used by every layer | — |

### Security (`app/security/`)

| File | Role | Created in | Injected into |
|---|---|---|---|
| `passwords.py` | `Argon2PasswordHasher.hash / verify` | `main.py` → `app.state.password_hasher` | `AuthService` via `get_password_hasher` |
| `tokens.py` | `JwtTokenService.create_access_token / decode_access_token` (HS256, `sub` = user id, `exp`) | `main.py` → `app.state.token_service` | `AuthService` via `get_token_service` |

### Data access (`app/repositories/`, `app/db/`)

| File | Role | Talks to |
|---|---|---|
| `db/session.py` | `create_db_engine` (pool, pre-ping, 3 s connect timeout), `create_session_factory` | PostgreSQL via psycopg |
| `db/models.py` | ORM classes `User`, `Task` mapped to the `users` and `tasks` tables | used by repositories and Alembic `env.py` |
| `repositories/user_repository.py` | `get_by_id`, `get_by_email`, `create` (turns a UNIQUE violation into `EmailAlreadyRegisteredError`) | `Session` |
| `repositories/task_repository.py` | `list_for_user` (filter, `ORDER BY due_date ASC NULLS LAST, id`), `get_for_user`, `create`, `update`, `delete` | `Session` |
| `repositories/health_repository.py` | `ping()` runs `SELECT 1`; on failure logs detail and raises `DatabaseUnavailableError` | `Session` |

### Database schema and data

| File | Role | Connected to |
|---|---|---|
| `api/alembic.ini` | Alembic settings (no URL inside) | `alembic/env.py` |
| `api/alembic/env.py` | Reads `DATABASE_URL`, connects, runs pending migrations | `app/db/models.py` (metadata), `versions/` |
| `api/alembic/versions/0001_create_users_and_tasks.py` | Creates `users`, `tasks`, constraints and index | PostgreSQL |
| `api/scripts/seed.py` | Two demo users + tasks, wired by hand through the **same services** as the API | `config`, repositories, services, security |

### Tests and tooling

| File | Role |
|---|---|
| `api/tests/fakes.py` | `FakeUserRepository`, `FakeTaskRepository`, `FakePasswordHasher`: in-memory, same methods as the real classes |
| `api/tests/conftest.py` | pytest fixtures: builds `TaskService(FakeTaskRepository())` and `AuthService(FakeUserRepository(), FakePasswordHasher(), JwtTokenService(...))` |
| `api/tests/test_*.py` | 30 tests: services (task and auth) and edge validation |
| `postman/task-api.postman_collection.json` | 31 requests: every endpoint's success case and at least one failure case, chained through collection variables |

---

## 5. Data model

```mermaid
erDiagram
    users ||--o{ tasks : "owns (ON DELETE CASCADE)"
    users {
        int id PK
        varchar(320) email "UNIQUE, stored lower-case"
        varchar(255) password_hash "Argon2id"
        timestamptz created_at
    }
    tasks {
        int id PK
        int user_id FK
        varchar(100) title "CHECK length 1-100"
        text description "nullable"
        date due_date "nullable"
        varchar(20) status "CHECK in (todo, in_progress, done), default todo"
        timestamptz created_at
        timestamptz updated_at
    }
```

Index `ix_tasks_user_id_due_date (user_id, due_date)` matches the list query.

The rules are enforced twice on purpose: Pydantic rejects bad input with a
helpful 400 at the edge, and the database `CHECK` / `UNIQUE` / `NOT NULL`
constraints are the last line of defence if any code path ever skips the edge.

---

## 6. Request walk-throughs

### 6.1 `POST /api/tasks` (create, the full happy path)

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant MW as log_requests
    participant FA as FastAPI router
    participant D as dependencies.py
    participant AS as AuthService
    participant TK as JwtTokenService
    participant UR as UserRepository
    participant TS as TaskService
    participant TR as TaskRepository
    participant PG as PostgreSQL

    C->>MW: POST /api/tasks  Authorization: Bearer eyJ...  {"title": "..."}
    MW->>FA: call_next(request)  (timer started)
    FA->>FA: match route → create_task()
    FA->>D: resolve dependencies
    D->>D: get_db_session → Session (one per request)
    D->>D: get_user_repository, get_auth_service (hasher + tokens from app.state)
    D->>AS: get_current_user → get_user_from_token(token)
    AS->>TK: decode_access_token → user_id
    AS->>UR: get_by_id(user_id)
    UR->>PG: SELECT ... FROM users WHERE id = $1
    PG-->>UR: row
    UR-->>D: User  (CurrentUser)
    D->>D: get_task_repository, get_task_service (same Session)
    FA->>FA: validate body against TaskCreate (trim title, length, status enum, date)
    FA->>TS: create_task(user.id, data)
    TS->>TR: create(user_id, title, description, due_date, status)
    TR->>PG: INSERT INTO tasks ... ; COMMIT
    PG-->>TR: new row (id, timestamps)
    TR-->>TS: Task
    TS-->>FA: Task
    FA->>FA: set Location: /api/tasks/{id}; serialise via TaskResponse
    FA-->>MW: 201 response
    MW->>MW: log "POST /api/tasks 201 12.3ms"
    MW-->>C: 201 + JSON + Location
    Note over D: after the response: get_db_session's finally → session.close()
```

### 6.2 What happens on each kind of failure

```mermaid
flowchart TD
    R["Request arrives"] --> M["log_requests middleware"]
    M --> RM{"Route exists?"}
    RM -- no --> E404["Starlette 404 → handle_http_exception<br/>404 Endpoint not found."]
    RM -- yes --> AUTH{"Protected route?<br/>valid Bearer token?"}
    AUTH -- "missing / bad / expired" --> E401["AuthenticationError → handle_app_error<br/>401 + WWW-Authenticate: Bearer"]
    AUTH -- "ok or public" --> VAL{"Body / query / path<br/>valid?"}
    VAL -- no --> E400["RequestValidationError → handle_validation_error<br/>400 + errors: {field: message}"]
    VAL -- yes --> SVC["Service runs"]
    SVC -- "not yours / not there" --> N404["NotFoundError → 404 Task not found."]
    SVC -- "done → todo, duplicate email" --> C409["ConflictError → 409"]
    SVC -- "DB unreachable (health)" --> S503["DatabaseUnavailableError → 503"]
    SVC -- "bug / unexpected" --> S500["any Exception → handle_unexpected_error<br/>500 safe message, traceback in log"]
    SVC -- ok --> OK["2xx response"]
    E404 & E401 & E400 & N404 & C409 & S503 & S500 & OK --> LOG["middleware logs method, path, status, duration"]
```

Every error body has the same shape:

```json
{ "success": false, "message": "Request validation failed.",
  "errors": { "title": "String should have at least 1 character" } }
```

`errors` only appears on 400 validation failures.

### 6.3 Sign in (FR-2)

```mermaid
sequenceDiagram
    participant C as Client
    participant R as routes/auth.py login
    participant S as AuthService
    participant U as UserRepository
    participant H as Argon2PasswordHasher
    participant T as JwtTokenService
    C->>R: POST /api/auth/login {email, password}
    R->>S: login(LoginRequest)  (email lower-cased by the schema)
    S->>U: get_by_email(email)
    alt no such user
        S->>H: hash(password)  (burn similar time)
        S-->>R: raise InvalidCredentialsError
        R-->>C: 401 "Invalid email or password."
    else user found
        S->>H: verify(stored_hash, password)
        alt wrong password
            S-->>R: raise InvalidCredentialsError
            R-->>C: 401 "Invalid email or password."  (identical)
        else correct
            S->>T: create_access_token(user.id)
            T-->>S: JWT {sub, iat, exp} signed with JWT_SECRET
            R-->>C: 200 {access_token, token_type: "bearer", expires_in}
        end
    end
```

### 6.4 Update with the FR-8 rule

```mermaid
flowchart LR
    A["PATCH /api/tasks/7<br/>{status: todo}"] --> B["TaskUpdate validates<br/>(≥1 field, enum ok)"]
    B --> C["TaskService.update_task"]
    C --> D["get_task(user, 7)<br/>→ repo.get_for_user"]
    D -- "None" --> E["404"]
    D -- "task" --> F{"task.status == done<br/>AND new status == todo?"}
    F -- yes --> G["409 A task that is done<br/>cannot be moved back to todo."]
    F -- no --> H["repo.update(task, only sent fields)<br/>→ 200 updated task"]
```

---

## 7. Dependency injection, step by step

FastAPI reads the type hints of a route function. A parameter written as
`Annotated[TaskService, Depends(get_task_service)]` means "before calling this
route, call `get_task_service` and pass me what it returns". `get_task_service`
itself has a parameter `Depends(get_task_repository)`, which has
`Depends(get_db_session)`, so FastAPI walks the chain from the bottom up:

```mermaid
flowchart BT
    req["Request"] --> sess["get_db_session<br/>yield Session"]
    st["app.state<br/>(built once in create_app)"] --> hasher["get_password_hasher"]
    st --> tokens["get_token_service"]
    sess --> urepo["get_user_repository<br/>UserRepository(session)"]
    sess --> trepo["get_task_repository<br/>TaskRepository(session)"]
    urepo --> auth["get_auth_service<br/>AuthService(users, hasher, tokens)"]
    hasher --> auth
    tokens --> auth
    bearer["HTTPBearer<br/>reads Authorization header"] --> cu["get_current_user"]
    auth --> cu
    trepo --> tsvc["get_task_service<br/>TaskService(tasks)"]
    cu --> route["create_task(data, user, service)"]
    tsvc --> route
```

Three properties make this proper dependency injection rather than hidden globals:

1. **Classes never create their collaborators.** `TaskService.__init__` receives a repository; it never imports SQLAlchemy.
2. **One place decides what is real.** `dependencies.py` (per request) and `create_app()` (once) are the only places that call constructors. The seed script does the same wiring by hand, and the tests do it with fakes.
3. **Per-request caching.** Inside one request, `get_db_session` runs once, so `UserRepository` and `TaskRepository` share the same `Session`. The code after `yield` closes it when the request ends.

---

## 8. Configuration flow

```mermaid
flowchart LR
    ex[".env.example<br/>(committed)"] -- "cp" --> env[".env<br/>(git-ignored)"]
    env -- "${POSTGRES_*}" --> dbsvc["db service env"]
    env -- "${POSTGRES_*} → DATABASE_URL<br/>${JWT_*}, LOG_LEVEL, SEED_*" --> apisvc["api service env"]
    apisvc --> settings["app/config.py Settings<br/>(validated: JWT_SECRET ≥ 32 chars)"]
    apisvc --> alembic["alembic/env.py<br/>DATABASE_URL"]
    apisvc --> seed["scripts/seed.py<br/>SEED_PASSWORD"]
    apisvc --> ep["docker-entrypoint.sh<br/>SEED_ON_STARTUP"]
```

No secret, password or address is written in the Python code. Changing machine
or environment means changing `.env`, never the code.
