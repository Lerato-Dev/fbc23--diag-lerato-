# Code walkthrough: from the entry point to the end

This document walks through every file in the project **in the order it runs**:
from typing `docker compose up` to a request being answered, then the files that
support testing. For each file you get:

- **What it does**: its job, in plain words
- **Key code**: the lines worth being able to explain
- **Uses**: the files it depends on (it imports them or reads them)
- **Used by**: the files that depend on it

Paths are relative to the project folder `fbc23-week3-lerato/`.

> Companion documents: [02-architecture.md](02-architecture.md) has the diagrams,
> [03-mapping-table.md](03-mapping-table.md) maps each idea back to Week 2.

---

## Contents

- [The big picture](#the-big-picture)
- [Part 1: Starting the system](#part-1-starting-the-system)
  1. `.env.example` → `.env`
  2. `docker-compose.yml`
  3. `api/Dockerfile`
  4. `api/requirements.txt`
  5. `api/.dockerignore`
  6. `api/docker-entrypoint.sh`
- [Part 2: Building the database](#part-2-building-the-database)
  7. `api/alembic.ini`
  8. `api/alembic/env.py`
  9. `api/alembic/versions/0001_create_users_and_tasks.py`
  10. `api/alembic/script.py.mako`
  11. `api/scripts/seed.py`
- [Part 3: Starting the application](#part-3-starting-the-application)
  12. `api/app/main.py` ← **the entry point**
  13. `api/app/config.py`
  14. `api/app/logging_config.py`
  15. `api/app/db/session.py`
  16. `api/app/security/passwords.py`
  17. `api/app/security/tokens.py`
- [Part 4: Handling a request](#part-4-handling-a-request)
  18. `api/app/api/middleware.py`
  19. `api/app/api/routes/health.py`, `auth.py`, `tasks.py`
  20. `api/app/schemas/auth.py`, `task.py`, `common.py`
  21. `api/app/api/dependencies.py`
  22. `api/app/services/auth_service.py`, `task_service.py`, `health_service.py`
  23. `api/app/services/interfaces.py`
  24. `api/app/repositories/user_repository.py`, `task_repository.py`, `health_repository.py`
  25. `api/app/db/models.py`
  26. `api/app/domain.py`
  27. `api/app/errors.py`
  28. `api/app/api/error_handlers.py`
- [Part 5: Testing](#part-5-testing)
  29. `api/pytest.ini`
  30. `api/tests/fakes.py`
  31. `api/tests/conftest.py`
  32. `api/tests/test_*.py`
  33. `postman/task-api.postman_collection.json`
- [Part 6: Supporting files](#part-6-supporting-files)
- [One request, start to finish](#one-request-start-to-finish)
- [Who uses whom: full table](#who-uses-whom-full-table)

---

## The big picture

```mermaid
flowchart TB
    subgraph start["Part 1-2: Starting the system"]
        ENV[".env"] --> DC["docker-compose.yml"]
        DC --> DF["api/Dockerfile"]
        DF --> EP["docker-entrypoint.sh"]
        EP --> AL["alembic → 0001 migration"]
        EP --> SEED["scripts/seed.py"]
        EP --> UV["uvicorn"]
    end
    subgraph app["Part 3: Starting the application"]
        UV --> MAIN["app/main.py<br/>create_app()"]
        MAIN --> CFG["config.py"]
        MAIN --> LOG["logging_config.py"]
        MAIN --> SES["db/session.py"]
        MAIN --> SEC["security/<br/>passwords.py · tokens.py"]
        MAIN --> MW["api/middleware.py"]
        MAIN --> EH["api/error_handlers.py"]
        MAIN --> RT["api/routes/*"]
    end
    subgraph req["Part 4: Handling a request"]
        RT --> SCH["schemas/*"]
        RT --> DEP["api/dependencies.py"]
        DEP --> SVC["services/*"]
        DEP --> REPO["repositories/*"]
        SVC --> IF["services/interfaces.py"]
        REPO --> MOD["db/models.py"]
        SVC --> ERR["errors.py"]
        REPO --> ERR
        ERR --> EH
        MOD --> DOM["domain.py"]
    end
    REPO --> PG[("PostgreSQL")]
```

The application has **three layers**, the same as Week 2:

| Layer | Folder | Job | Week 2 equivalent |
|---|---|---|---|
| HTTP edge | `app/api/`, `app/schemas/` | Receive the request, validate it, send a response | `routes/`, `controllers/`, `types/` (Zod) |
| Business rules | `app/services/` | Decide what is allowed | `services/` |
| Data access | `app/repositories/`, `app/db/` | Talk to the database (the only SQL) | `models/taskModel.ts`, `config/database.ts` |

Each layer only talks to the layer directly below it.

---

## Part 1: Starting the system

Everything begins with two commands:

```powershell
Copy-Item .env.example .env
docker compose up --build
```

### 1. `.env.example` → `.env`

**What it does:** Holds every setting that changes between machines: database
username and password, the token secret, the port, the log level, demo-data settings.
`.env.example` is committed to Git with safe placeholder values; you copy it to `.env`
(git-ignored) and change the values there.

**Key settings:**
```ini
POSTGRES_USER=taskapi           # database login
POSTGRES_PASSWORD=change-me-local-only
POSTGRES_DB=taskapi             # database name
API_PORT=8000                   # port on YOUR machine
JWT_SECRET=...                  # signs tokens; must be at least 32 characters
SEED_ON_STARTUP=true            # create demo users on startup
SEED_PASSWORD=DemoPass123       # password for the demo users
```

**Uses:** nothing.
**Used by:** `docker-compose.yml`, which reads it automatically because it sits in the same folder.

---

### 2. `docker-compose.yml`

**What it does:** Describes the whole system: **two containers** (`db` and `api`)
and **one volume** (`pgdata`). `docker compose up` reads this file and starts
everything in the right order.

**Key code:**

```yaml
db:
  image: postgres:17-alpine            # ready-made PostgreSQL image
  volumes:
    - pgdata:/var/lib/postgresql/data  # data lives in a named volume
  healthcheck:
    test: ["CMD-SHELL", "pg_isready -U $${POSTGRES_USER} -d $${POSTGRES_DB}"]

api:
  build: ./api                         # build the image from api/Dockerfile
  depends_on:
    db:
      condition: service_healthy       # wait until PostgreSQL accepts connections
  environment:
    DATABASE_URL: postgresql+psycopg://${POSTGRES_USER}:${POSTGRES_PASSWORD}@db:5432/${POSTGRES_DB}
    JWT_SECRET: ${JWT_SECRET:?Set JWT_SECRET in .env}
  ports:
    - "${API_PORT:-8000}:8000"         # your machine's port → container port 8000
```

Things to be able to explain:
- `${POSTGRES_USER}` is replaced with the value from `.env` before anything starts.
- `${JWT_SECRET:?...}` means "stop with this error message if it is missing".
- `${API_PORT:-8000}` means "use 8000 if it is not set".
- `@db:5432` in `DATABASE_URL`: inside Docker's private network, the database's
  hostname is simply the service name `db`.
- The `db` service has **no `ports:`**, so the database cannot be reached from your
  machine, only from the `api` container.
- `$$` stops Compose from substituting a variable, so the shell inside the
  container does it instead.

**Uses:** `.env` (values), `api/Dockerfile` (via `build: ./api`).
**Used by:** you, through `docker compose ...` commands.

---

### 3. `api/Dockerfile`

**What it does:** The recipe for building the **api image**: a small Linux system
with Python, your packages and your code inside it.

**Key code:**
```dockerfile
FROM python:3.13-slim            # start from Linux (Debian) + Python 3.13
WORKDIR /app                     # all following commands run in /app
COPY requirements.txt .
RUN pip install -r requirements.txt   # install packages (cached layer)
COPY . .                         # then copy the code
RUN sed -i 's/\r$//' docker-entrypoint.sh && chmod +x docker-entrypoint.sh \
    && useradd --system --uid 1001 --no-create-home appuser
USER appuser                     # don't run as root
EXPOSE 8000
ENTRYPOINT ["./docker-entrypoint.sh"]
```

Things to be able to explain:
- **Layer caching:** `requirements.txt` is copied and installed *before* the rest of
  the code. Docker reuses the cached result of each step if its inputs have not
  changed, so editing a `.py` file does not reinstall every package.
- **`sed -i 's/\r$//'`** removes Windows line endings. Linux cannot run a script
  that ends its lines with `\r\n`.
- **`USER appuser`**: if someone ever broke into the container, they would not be root.
- **`ENTRYPOINT`** is the command that runs when the container starts.

**Uses:** `requirements.txt`, `.dockerignore`, every file in `api/` (copied in), `docker-entrypoint.sh`.
**Used by:** `docker-compose.yml` (`build: ./api`).

---

### 4. `api/requirements.txt`

**What it does:** Lists the Python packages with **exact versions**, so every build
installs exactly the same thing (Week 2's `package.json` + `pnpm-lock.yaml` in one file).

| Package | Why it is here | Used in |
|---|---|---|
| `fastapi` | The web framework | `main.py`, `api/*` |
| `uvicorn[standard]` | The server that runs FastAPI | `docker-entrypoint.sh` |
| `pydantic`, `email-validator` | Request validation (Zod's job) | `schemas/*` |
| `pydantic-settings` | Read settings from environment variables | `config.py` |
| `SQLAlchemy` | Talk to the database from Python | `db/*`, `repositories/*` |
| `alembic` | Database migrations | `alembic/*` |
| `psycopg[binary]` | The PostgreSQL driver SQLAlchemy uses | (via `DATABASE_URL`'s `+psycopg`) |
| `PyJWT` | Create and check tokens | `security/tokens.py` |
| `argon2-cffi` | Hash passwords | `security/passwords.py` |
| `pytest` | Run the tests | `tests/*` |

**Uses:** nothing. **Used by:** `Dockerfile` (`pip install -r requirements.txt`).

---

### 5. `api/.dockerignore`

**What it does:** Lists files that must **not** be copied into the image by
`COPY . .`: mainly `.env` (secrets) and Python cache folders.

**Uses:** nothing. **Used by:** Docker, during the build.

---

### 6. `api/docker-entrypoint.sh`

**What it does:** The **first thing that runs** when the api container starts. It
does three jobs in order: migrate the database, optionally seed it, then start the server.

**Key code:**
```sh
set -e                                   # stop at the first failing command
alembic upgrade head                     # 1. build/update the database schema
if [ "${SEED_ON_STARTUP:-false}" = "true" ]; then
  python -m scripts.seed                 # 2. create demo users and tasks
fi
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --no-access-log   # 3. start
```

Things to be able to explain:
- **`set -e`**: if the migration fails, the API never starts on a broken database.
- **`app.main:app`** means "import the module `app/main.py` and serve the variable
  named `app` inside it". **This is where your Python code starts running.**
- **`--host 0.0.0.0`**: listen on every network interface. That is required inside
  a container, otherwise Docker's port forwarding could not reach it. (It is why
  `http://0.0.0.0:8000` doesn't work in a browser: it is a listening instruction,
  not an address to visit.)
- **`exec`** replaces the shell with uvicorn, so when Docker says "stop",
  uvicorn receives the signal directly and shuts down cleanly.
- **`--no-access-log`**: uvicorn's own request log is switched off because
  `middleware.py` already logs every request.

**Uses:** `alembic.ini` + `alembic/` (step 1), `scripts/seed.py` (step 2), `app/main.py` (step 3).
**Used by:** `Dockerfile` (`ENTRYPOINT`).

---

## Part 2: Building the database

### 7. `api/alembic.ini`

**What it does:** Alembic's settings file. It mainly says *where the migration
scripts are* (`script_location = alembic`) and how Alembic should log. It
deliberately **does not** contain the database address, because that comes from
the environment.

**Uses:** nothing. **Used by:** the `alembic` command in `docker-entrypoint.sh`, which then loads `alembic/env.py`.

---

### 8. `api/alembic/env.py`

**What it does:** The script Alembic runs to **connect to the database and apply
migrations**.

**Key code:**
```python
from app.db.models import Base

database_url = os.environ.get("DATABASE_URL")
if not database_url:
    raise RuntimeError("DATABASE_URL is not set...")
config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))
target_metadata = Base.metadata
```

Things to be able to explain:
- The address comes from the `DATABASE_URL` environment variable, which `docker-compose.yml` builds from `.env`.
- `target_metadata = Base.metadata` tells Alembic what the Python models look
  like. That is only needed if you later run `alembic revision --autogenerate` to
  write a new migration automatically.
- Alembic keeps a table called **`alembic_version`** holding the last migration
  it applied. `alembic upgrade head` only runs migrations newer than that, so
  running it on every start is safe.

**Uses:** `app/db/models.py` (`Base`), the `versions/` folder.
**Used by:** `alembic.ini` (`script_location`), i.e. the `alembic upgrade head` command.

---

### 9. `api/alembic/versions/0001_create_users_and_tasks.py`

**What it does:** The **migration**: a versioned script that creates the two tables.
`upgrade()` builds them; `downgrade()` removes them.

**What it creates:**

| Table | Columns | Rules the database enforces |
|---|---|---|
| `users` | `id`, `email`, `password_hash`, `created_at` | `email` is UNIQUE |
| `tasks` | `id`, `user_id`, `title`, `description`, `due_date`, `status`, `created_at`, `updated_at` | `user_id` → `users.id` (ON DELETE CASCADE); `status` IN ('todo','in_progress','done'); title length 1–100 |

Plus an index on `(user_id, due_date)` to make "list my tasks, soonest first" fast.

Things to be able to explain:
- `revision = "0001"`, `down_revision = None`: this is the first migration. A
  second one would say `down_revision = "0001"`, forming a chain.
- The database repeats the validation rules (CHECK constraints) as a **last line of
  defence**, in case any code path ever skipped validation.

**Uses:** nothing from the app (it describes tables directly).
**Used by:** `alembic/env.py` (runs it). Must match `app/db/models.py`.

---

### 10. `api/alembic/script.py.mako`

**What it does:** A template. When you run `alembic revision -m "..."`, Alembic fills
it in to create a new, empty migration file in `versions/`. It is not used at runtime.

**Used by:** the `alembic revision` command only.

---

### 11. `api/scripts/seed.py`

**What it does:** Creates **two demo users** (`lerato@example.com`, `thabo@example.com`)
with a few tasks each, so the system can be demonstrated straight away. Runs on
startup if `SEED_ON_STARTUP=true`, or manually with
`docker compose exec api python -m scripts.seed`.

**Key code:**
```python
with session_factory() as session:
    users = UserRepository(session)
    auth = AuthService(users, Argon2PasswordHasher(), JwtTokenService(...))
    tasks = TaskService(TaskRepository(session))

    for email, task_list in demo_data(date.today()).items():
        if users.get_by_email(email) is not None:
            continue                      # already there: skip (safe to re-run)
        user = auth.register(RegisterRequest(email=email, password=password))
        for task in task_list:
            tasks.create_task(user.id, task)
```

Things to be able to explain:
- It does **not** write SQL directly. It goes through the **same services** as the
  API, so passwords are hashed and every validation rule applies.
- It does the dependency wiring **by hand**, exactly as `dependencies.py` does
  per request. This shows that the services don't care who builds them.
- The demo password comes from `SEED_PASSWORD`, so no password is written in the code.

**Uses:** `config.py`, `logging_config.py`, `db/session.py`, `domain.py`,
`repositories/user_repository.py`, `repositories/task_repository.py`,
`schemas/auth.py`, `schemas/task.py`, `security/passwords.py`, `security/tokens.py`,
`services/auth_service.py`, `services/task_service.py`.
**Used by:** `docker-entrypoint.sh`.

---

## Part 3: Starting the application

### 12. `api/app/main.py`: **the entry point**

**What it does:** Builds the FastAPI application. Uvicorn imports this file and
serves the `app` object at the bottom. It is Week 2's `server.ts`.

**Key code (the startup sequence):**
```python
def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()          # 1. config
    configure_logging(settings.log_level)          # 2. logging
    engine = create_db_engine(settings.database_url)   # 3. shared objects

    app = FastAPI(title=..., lifespan=lifespan)    # 4. create the app
    app.state.session_factory = create_session_factory(engine)
    app.state.password_hasher = Argon2PasswordHasher()
    app.state.token_service = JwtTokenService(secret=..., algorithm=..., expires_minutes=...)

    app.middleware("http")(log_requests)           # 5. middleware
    register_error_handlers(app)                   # 6. error handlers
    app.include_router(health.router)              # 7. routes
    app.include_router(auth.router)
    app.include_router(tasks.router)
    return app

app = create_app()
```

Things to be able to explain:
- **Same order as Week 2**: config → create app → middleware → routes. Uvicorn then listens.
- **`app.state`** is a place to keep objects that live for the whole life of the
  server. They are created **once** here and reused by every request (see `dependencies.py`).
- **`lifespan`** is code that runs at startup (before `yield`) and shutdown (after
  `yield`). Here, shutdown closes the database connection pool (`engine.dispose()`).
- If `DATABASE_URL` or `JWT_SECRET` is missing or invalid, `get_settings()` fails
  on line 1 and the API never starts. Failing early is deliberate.

**Uses:** `config.py`, `logging_config.py`, `db/session.py`, `security/passwords.py`,
`security/tokens.py`, `api/middleware.py`, `api/error_handlers.py`,
`api/routes/health.py`, `api/routes/auth.py`, `api/routes/tasks.py`.
**Used by:** uvicorn (`app.main:app` in `docker-entrypoint.sh`).

---

### 13. `api/app/config.py`

**What it does:** Reads the settings from **environment variables** and
**validates** them, using `pydantic-settings`.

**Key code:**
```python
class Settings(BaseSettings):
    database_url: str                         # from DATABASE_URL (required)
    jwt_secret: str = Field(min_length=32)    # from JWT_SECRET (required, ≥ 32 chars)
    jwt_algorithm: str = "HS256"
    jwt_expires_minutes: int = Field(default=60, gt=0)
    log_level: str = "INFO"

@lru_cache
def get_settings() -> Settings:
    return Settings()
```

Things to be able to explain:
- Each field name matches an environment variable (case does not matter).
- Fields with no default (`database_url`, `jwt_secret`) are **required**.
- `@lru_cache` means the environment is read once; later calls return the same object.

**Uses:** nothing in the project (reads the environment).
**Used by:** `main.py`, `scripts/seed.py`.

---

### 14. `api/app/logging_config.py`

**What it does:** Sets the format and level of log messages. Logs are printed to
the console, which Docker collects (`docker compose logs api`).

**Format produced:** `2026-11-29 10:15:02 INFO  [app.requests] GET /api/health 200 4.2ms`

**Uses:** nothing. **Used by:** `main.py`, `scripts/seed.py`.

---

### 15. `api/app/db/session.py`

**What it does:** Creates the **connection to PostgreSQL**.

**Key code:**
```python
def create_db_engine(database_url, connect_timeout_seconds=3):
    return create_engine(database_url, pool_pre_ping=True,
                         connect_args={"connect_timeout": connect_timeout_seconds})

def create_session_factory(engine):
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
```

Things to be able to explain:
- The **engine** is a pool of open database connections, created once at startup.
- A **Session** is one conversation with the database. Every request gets its own
  from the **session factory** (see `get_db_session` in `dependencies.py`).
- `pool_pre_ping`: test a pooled connection before using it, so the API recovers if PostgreSQL restarts.
- `connect_timeout=3`: give up after 3 seconds, so the health check returns 503
  instead of hanging when the database is down (this was a bug found during testing).

**Uses:** nothing in the project (SQLAlchemy).
**Used by:** `main.py`, `scripts/seed.py`.

---

### 16. `api/app/security/passwords.py`

**What it does:** **Hashes** passwords and **checks** them, using Argon2id
(OWASP's first recommendation).

**Key code:**
```python
class Argon2PasswordHasher:
    def hash(self, password: str) -> str:
        return self._hasher.hash(password)

    def verify(self, password_hash: str, password: str) -> bool:
        try:
            return self._hasher.verify(password_hash, password)
        except (VerifyMismatchError, VerificationError, InvalidHashError):
            return False
```

Things to be able to explain:
- A hash is **one-way**: you cannot get the password back from it, only check whether a guess matches.
- Each hash contains its own random **salt**, so two users with the same password get different hashes.

**Uses:** nothing in the project (`argon2-cffi`).
**Used by:** `main.py` (stored in `app.state.password_hasher`), `scripts/seed.py`.
Reaches `AuthService` through `dependencies.get_password_hasher`.

---

### 17. `api/app/security/tokens.py`

**What it does:** Creates and checks **JWT access tokens**.

**Key code:**
```python
def create_access_token(self, user_id: int) -> str:
    payload = {"sub": str(user_id), "iat": now, "exp": now + timedelta(...)}
    return jwt.encode(payload, self._secret, algorithm=self._algorithm)

def decode_access_token(self, token: str) -> int:
    try:
        payload = jwt.decode(token, self._secret, algorithms=[self._algorithm],
                             options={"require": ["exp", "sub"]})
        return int(payload["sub"])
    except (jwt.PyJWTError, ValueError, KeyError) as exc:
        raise AuthenticationError("Invalid or expired token.") from exc
```

Things to be able to explain:
- A JWT has three parts: header, **payload** (`sub` = user id, `exp` = expiry), and
  a **signature** made with `JWT_SECRET`. Anyone can *read* the payload, but nobody
  can *change* it without the secret, because the signature would no longer match.
- `algorithms=[...]` is a fixed list, so an attacker cannot send a token with `"alg": "none"`.
- Any problem (bad signature, expired, garbage) becomes `AuthenticationError` → 401.

**Uses:** `errors.py` (`AuthenticationError`).
**Used by:** `main.py` (stored in `app.state.token_service`), `scripts/seed.py`,
`tests/conftest.py`, `tests/test_auth_service.py`. Reaches `AuthService` through
`dependencies.get_token_service`.

---

## Part 4: Handling a request

The server is now listening. This part follows a request **inward** through the
layers (middleware → route → validation → dependencies → service → repository →
database) and then **back out** (errors → error handlers → response).

### 18. `api/app/api/middleware.py`

**What it does:** Wraps **every** request. It starts a timer, lets the request
through, and logs one line when it finishes: method, path, status and duration.

**Key code:**
```python
async def log_requests(request, call_next):
    start = time.perf_counter()
    status_code = 500
    try:
        response = await call_next(request)    # everything else happens in here
        status_code = response.status_code
        return response
    finally:
        duration_ms = (time.perf_counter() - start) * 1000
        logger.info("%s %s %s %.1fms", request.method, request.url.path, status_code, duration_ms)
```

Things to be able to explain:
- `call_next(request)` passes the request on to the router (like Express's `next()`).
- `finally` runs even if the route crashed. `status_code` starts at 500 so a crash is logged as 500.

**Uses:** nothing in the project.
**Used by:** `main.py` (`app.middleware("http")(log_requests)`).

---

### 19. `api/app/api/routes/`: `health.py`, `auth.py`, `tasks.py`

**What they do:** Map a **URL + HTTP method** to a Python function. They are kept
thin, like Week 2's controllers: take the validated input, call **one** service
method, return the result.

| File | Endpoints | Requirement |
|---|---|---|
| `health.py` | `GET /api/health` | FR-9 |
| `auth.py` | `POST /api/auth/register`, `POST /api/auth/login` | FR-1, FR-2 |
| `tasks.py` | `POST /api/tasks`, `GET /api/tasks`, `GET/PATCH/DELETE /api/tasks/{task_id}` | FR-3 to FR-8 |

**Key code (`tasks.py`):**
```python
router = APIRouter(prefix="/api/tasks", tags=["Tasks"])
TaskId = Annotated[int, Path(ge=1, le=2_147_483_647)]

@router.post("", status_code=201, response_model=TaskResponse)
def create_task(data: TaskCreate, response: Response,
                user: CurrentUser, service: TaskServiceDep):
    task = service.create_task(user.id, data)
    response.headers["Location"] = f"{router.prefix}/{task.id}"
    return task
```

Every parameter of a route function means something to FastAPI:

| Parameter | What FastAPI does with it |
|---|---|
| `data: TaskCreate` | Parse the JSON body and validate it against `TaskCreate` (`schemas/task.py`). Fails → 400. |
| `task_id: TaskId` | Take `{task_id}` from the URL, convert it to an int, check its range. Fails → 400. |
| `status_filter: ... Query(alias="status")` | Read `?status=...` from the URL and check it is a `TaskStatus`. Fails → 400. |
| `user: CurrentUser` | Run `get_current_user` (`dependencies.py`). No valid token → 401. |
| `service: TaskServiceDep` | Run `get_task_service` (`dependencies.py`) and pass in the result. |
| `response: Response` | Give the function the response object, so it can add the `Location` header. |
| `response_model=TaskResponse` | Filter and shape what is returned. |

**Uses:**
- `health.py` → `dependencies.py` (`HealthServiceDep`), `schemas/common.py`
- `auth.py` → `dependencies.py` (`AuthServiceDep`), `schemas/auth.py`, `schemas/common.py`
- `tasks.py` → `dependencies.py` (`CurrentUser`, `TaskServiceDep`), `schemas/task.py`, `schemas/common.py`, `domain.py`

**Used by:** `main.py` (`app.include_router(...)`).

---

### 20. `api/app/schemas/`: `auth.py`, `task.py`, `common.py`

**What they do:** Define the **shape** of data coming in and going out, using
Pydantic. This is **validation at the edge** (Zod's job in Week 2): bad data is
stopped here, before any business rule runs.

**`schemas/auth.py`**

| Class | Direction | Rules |
|---|---|---|
| `RegisterRequest` | in | `email` must be a valid email (lower-cased); `password` 8–128 chars; no unknown fields |
| `LoginRequest` | in | any non-empty `email` (so every wrong email gets the same 401) and `password` |
| `UserResponse` | out | `id`, `email`, `created_at`. **There is no password field, so it can never be sent.** |
| `TokenResponse` | out | `access_token`, `token_type`, `expires_in` |

**`schemas/task.py`**

| Class | Direction | Rules |
|---|---|---|
| `TaskCreate` | in | `title` 1–100 chars after trimming; `description` ≤ 1000, optional; `due_date` optional `YYYY-MM-DD`; `status` defaults to `todo` |
| `TaskUpdate` | in | every field optional, but at least one must be sent; `title` and `status` cannot be `null` |
| `TaskResponse` | out | the task fields (not `user_id`) |

**`schemas/common.py`**: `ErrorResponse` (`success`, `message`, `errors`) and
`HealthResponse`. Used in the routes' `responses=` so Swagger documents the error shape.

Things to be able to explain:
- `extra="forbid"`: a typo like `"titel"` is rejected (400), not silently ignored.
- `from_attributes=True` on response models lets FastAPI read values straight from
  a database object (`task.title`) instead of needing a dictionary.

**Uses:** `domain.py` (`task.py` only).
**Used by:** `routes/*`, `services/auth_service.py`, `services/task_service.py`,
`scripts/seed.py`, `tests/*`.

---

### 21. `api/app/api/dependencies.py`

**What it does:** The **dependency injection wiring**. It decides how each route
gets its service, and how each service gets its repository. It is also the
**guard** that checks the token on protected routes.

**Key code:**
```python
def get_db_session(request: Request) -> Iterator[Session]:
    session = request.app.state.session_factory()   # one Session per request
    try:
        yield session
    finally:
        session.close()                             # always closed afterwards

def get_task_repository(session: DbSession) -> TaskRepository:
    return TaskRepository(session)

def get_task_service(tasks = Depends(get_task_repository)) -> TaskService:
    return TaskService(tasks)

def get_auth_service(users = Depends(get_user_repository),
                     hasher = Depends(get_password_hasher),
                     tokens = Depends(get_token_service)) -> AuthService:
    return AuthService(users, hasher, tokens)

def get_current_user(credentials = Depends(bearer_scheme),
                     auth_service = Depends(get_auth_service)):
    if credentials is None:
        raise AuthenticationError("Authentication required.")
    return auth_service.get_user_from_token(credentials.credentials)

CurrentUser    = Annotated[UserRecord, Depends(get_current_user)]
TaskServiceDep = Annotated[TaskService, Depends(get_task_service)]
```

**How `Depends` works, step by step** (for `POST /api/tasks`):

```text
1. get_db_session          → opens Session S
2. get_user_repository(S)  → UserRepository(S)
3. get_password_hasher     → the one hasher from app.state
4. get_token_service       → the one token service from app.state
5. get_auth_service        → AuthService(user repo, hasher, tokens)
6. bearer_scheme           → reads the "Authorization: Bearer ..." header
7. get_current_user        → checks the token → the signed-in user (or 401)
8. get_task_repository(S)  → TaskRepository(S)   ← same Session S, reused
9. get_task_service        → TaskService(task repo)
10. create_task(data, response, user, service) runs
11. after the response: get_db_session's finally → S.close()
```

Things to be able to explain:
- FastAPI runs each dependency **once per request** and reuses the result, so both
  repositories share Session S.
- The code after `yield` runs when the request is finished (cleanup).
- `HTTPBearer(auto_error=False)` means "don't raise your own error if the header is
  missing; give me `None`", so the 401 is ours and has our JSON shape.

**Uses:** `errors.py`, `repositories/user_repository.py`, `repositories/task_repository.py`,
`repositories/health_repository.py`, `services/auth_service.py`,
`services/task_service.py`, `services/health_service.py`, `services/interfaces.py`.
Also reads `app.state` (filled by `main.py`).
**Used by:** `routes/health.py`, `routes/auth.py`, `routes/tasks.py`.

---

### 22. `api/app/services/`: `auth_service.py`, `task_service.py`, `health_service.py`

**What they do:** Hold the **business rules**. They know nothing about HTTP (no
status codes) and nothing about SQL. They receive their collaborators in the
constructor and raise **domain errors** when something isn't allowed.

**`task_service.py`: `TaskService(tasks)`**

| Method | Rule | Raises |
|---|---|---|
| `list_tasks(user_id, status)` | Only this user's tasks, optional status filter | – |
| `get_task(user_id, task_id)` | Must exist **and** belong to this user | `NotFoundError` |
| `create_task(user_id, data)` | Saves a new task for this user | – |
| `update_task(user_id, task_id, data)` | Only the fields sent (`exclude_unset=True`); **FR-8: done → todo is not allowed** | `NotFoundError`, `InvalidStatusTransitionError` |
| `delete_task(user_id, task_id)` | Must exist and belong to this user | `NotFoundError` |

```python
def update_task(self, user_id, task_id, data):
    task = self.get_task(user_id, task_id)
    changes = data.model_dump(exclude_unset=True)
    if task.status == TaskStatus.DONE and changes.get("status") == TaskStatus.TODO:
        raise InvalidStatusTransitionError("A task that is done cannot be moved back to todo.")
    return self.tasks.update(task, changes)
```

**`auth_service.py`: `AuthService(users, hasher, tokens)`**

| Method | Rule | Raises |
|---|---|---|
| `register(data)` | Email must be new; store only the hash | `EmailAlreadyRegisteredError` |
| `login(data)` | Same error for unknown email and wrong password; hash anyway when the email is unknown, so response time gives nothing away | `InvalidCredentialsError` |
| `get_user_from_token(token)` | Token must be valid and the user must still exist | `AuthenticationError` |

**`health_service.py`: `HealthService(health)`**: `check()` asks the repository to
ping the database and returns `{"status": "ok", "database": "reachable"}`.

Things to be able to explain:
- Another user's task gives **404, not 403**, so a user cannot even find out that the task exists.
- Services raise errors; they never choose a status code. That is `error_handlers.py`'s job.

**Uses:**
- `task_service.py` → `domain.py`, `errors.py`, `schemas/task.py`, `services/interfaces.py`
- `auth_service.py` → `errors.py`, `schemas/auth.py`, `services/interfaces.py`
- `health_service.py` → `services/interfaces.py`

**Used by:** `dependencies.py` (builds them per request), `scripts/seed.py`,
`tests/conftest.py`, `tests/test_*_service.py`.

---

### 23. `api/app/services/interfaces.py`

**What it does:** Defines **contracts** (Python `Protocol`s): "a task repository
is anything that has `list_for_user`, `get_for_user`, `create`, `update`, `delete`".
The services are written against these contracts, not against the real classes.

| Protocol | The real class that fits it | The test fake that fits it |
|---|---|---|
| `UserRepositoryProtocol` | `UserRepository` | `FakeUserRepository` |
| `TaskRepositoryProtocol` | `TaskRepository` | `FakeTaskRepository` |
| `HealthRepositoryProtocol` | `HealthRepository` | – |
| `PasswordHasher` | `Argon2PasswordHasher` | `FakePasswordHasher` |
| `TokenService` | `JwtTokenService` | (the real one is used in tests) |

Things to be able to explain:
- Neither the real classes nor the fakes inherit from these Protocols. Python
  checks the **shape** (the method names and types). That is called *structural typing*.
- This is what lets the tests pass fakes into the services without changing the services.

**Uses:** `domain.py`.
**Used by:** `services/*`, `dependencies.py`.

---

### 24. `api/app/repositories/`: `user_repository.py`, `task_repository.py`, `health_repository.py`

**What they do:** The **only code that talks to the database**. Each one receives a
Session in its constructor.

**`task_repository.py`: `TaskRepository(session)`**
```python
def list_for_user(self, user_id, status=None):
    stmt = select(Task).where(Task.user_id == user_id)
    if status is not None:
        stmt = stmt.where(Task.status == status)
    stmt = stmt.order_by(Task.due_date.asc().nulls_last(), Task.id.asc())
    return list(self.session.scalars(stmt))
```
This becomes the SQL:
`SELECT * FROM tasks WHERE user_id = $1 [AND status = $2] ORDER BY due_date ASC NULLS LAST, id ASC`

| Method | What it does |
|---|---|
| `list_for_user` | Query above |
| `get_for_user(task_id, user_id)` | `WHERE id = ? AND user_id = ?`, which is where ownership is enforced |
| `create(...)` | `add` → `commit` → `refresh` (to load `id` and timestamps set by the database) |
| `update(task, changes)` | set each changed field → `commit` → `refresh` |
| `delete(task)` | `delete` → `commit` |

**`user_repository.py`: `UserRepository(session)`**: `get_by_id`, `get_by_email`,
`create`. If two people register the same email at the same moment, the database's
UNIQUE rule rejects the second one; `create` catches that `IntegrityError` and
raises `EmailAlreadyRegisteredError` (→ 409).

**`health_repository.py`: `HealthRepository(session)`**: `ping()` runs
`SELECT 1`. If it fails, it logs the real error and raises `DatabaseUnavailableError` (→ 503).

**Uses:**
- `task_repository.py` → `db/models.py` (`Task`), `domain.py`
- `user_repository.py` → `db/models.py` (`User`), `errors.py`
- `health_repository.py` → `errors.py`

**Used by:** `dependencies.py`, `scripts/seed.py`.

---

### 25. `api/app/db/models.py`

**What it does:** Describes the `users` and `tasks` tables as **Python classes**
(the ORM, Object-Relational Mapper). A row becomes an object; `task.title` reads the
`title` column.

**Key code:**
```python
class Task(Base):
    __tablename__ = "tasks"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(100))
    status: Mapped[TaskStatus] = mapped_column(Enum(TaskStatus, native_enum=False, ...))
    ...
```

Things to be able to explain:
- `models.py` **describes** the tables for Python; the **migration** (`0001_...`)
  **creates** them in the database. They must describe the same columns.
- `status` is stored as text (`'done'`) but comes back as the Python enum `TaskStatus.DONE`.

**Uses:** `domain.py`.
**Used by:** `repositories/task_repository.py`, `repositories/user_repository.py`, `alembic/env.py`.

---

### 26. `api/app/domain.py`

**What it does:** Defines `TaskStatus`, the three allowed values: `todo`,
`in_progress`, `done`. It lives in its own file because **every layer** needs it.

**Uses:** nothing.
**Used by:** `db/models.py`, `schemas/task.py`, `services/interfaces.py`,
`services/task_service.py`, `repositories/task_repository.py`, `routes/tasks.py`,
`scripts/seed.py`, `tests/fakes.py`, `tests/test_task_service.py`.

---

### 27. `api/app/errors.py`

**What it does:** Defines the **domain errors**: the "something expected went
wrong" exceptions. They carry a client-safe message and **no HTTP status code**.

```text
AppError
├── AuthenticationError            → 401
│   └── InvalidCredentialsError    ("Invalid email or password.")
├── NotFoundError                  → 404
├── ConflictError                  → 409
│   ├── EmailAlreadyRegisteredError
│   └── InvalidStatusTransitionError  (FR-8)
└── DatabaseUnavailableError       → 503
```
(The status codes are added by `error_handlers.py`, not here.)

**Uses:** nothing.
**Used by:** raised by `services/auth_service.py`, `services/task_service.py`,
`repositories/user_repository.py`, `repositories/health_repository.py`,
`security/tokens.py`, `dependencies.py`; caught by `api/error_handlers.py`; checked in `tests/*`.

---

### 28. `api/app/api/error_handlers.py`

**What it does:** Turns **every** error into a JSON response with the right status
code. It is Week 2's `errorHandler` middleware.

| Exception | Handler | Response |
|---|---|---|
| `AppError` subclasses | `handle_app_error` | 401 / 404 / 409 / 503 + the error's message (401 also adds `WWW-Authenticate: Bearer`) |
| `RequestValidationError` (bad body, query or path) | `handle_validation_error` | **400** + `errors: {field: message}` (FastAPI's default would be 422) |
| Invalid JSON | `handle_validation_error` | 400 "Request body is not valid JSON." |
| Unknown URL / wrong method | `handle_http_exception` | 404 "Endpoint not found." / 405 |
| **Anything else** (a bug) | `handle_unexpected_error` | **500** "An unexpected error occurred..." and the full traceback **only in the log** |

**Key code:**
```python
STATUS_BY_ERROR = [
    (AuthenticationError, 401),
    (NotFoundError, 404),
    (ConflictError, 409),
    (DatabaseUnavailableError, 503),
]
```

Every error body looks the same:
```json
{ "success": false, "message": "...", "errors": { "title": "..." } }
```

Things to be able to explain:
- In Express you called `next(err)` and the error middleware had to be registered
  **last**. In FastAPI you just `raise`, and handlers are matched by **exception
  type**, so their order of registration does not matter.
- No internal detail ever reaches the client: the 500 message is generic, and the details go to `logger.exception`.

**Uses:** `errors.py`.
**Used by:** `main.py` (`register_error_handlers(app)`).

---

## Part 5: Testing

### 29. `api/pytest.ini`

**What it does:** Tells pytest where the tests are (`testpaths = tests`) and to
treat `api/` as the import root (`pythonpath = .`), so `from app...` works.

**Used by:** the `pytest` command (`docker compose exec api pytest`).

---

### 30. `api/tests/fakes.py`

**What it does:** **In-memory stand-ins** for the database and the password
hasher. They have the same methods as the real classes, so the services cannot
tell the difference.

| Fake | Pretends to be | How it stores data |
|---|---|---|
| `FakeUserRepository` | `UserRepository` | a Python dict |
| `FakeTaskRepository` | `TaskRepository` | a dict, sorted in the same order as the SQL (due date, no-date last, id) |
| `FakePasswordHasher` | `Argon2PasswordHasher` | `"hashed::<password>"`, readable on purpose so tests can check it |

**Uses:** `domain.py`.
**Used by:** `tests/conftest.py`, `tests/test_auth_service.py`.

---

### 31. `api/tests/conftest.py`

**What it does:** pytest **fixtures**: ready-made objects every test can ask for by
name. Each test gets **fresh** fakes, so tests never affect each other.

```python
@pytest.fixture
def task_service(task_repo):
    return TaskService(task_repo)      # same constructor as the API, fake passed in

@pytest.fixture
def auth_service(user_repo, token_service):
    return AuthService(user_repo, FakePasswordHasher(), token_service)
```

This is dependency injection a third time (after `dependencies.py` and `seed.py`),
this time with fakes.

**Uses:** `security/tokens.py`, `services/auth_service.py`, `services/task_service.py`, `tests/fakes.py`.
**Used by:** every test file (pytest injects fixtures by parameter name).

---

### 32. `api/tests/test_task_service.py`, `test_auth_service.py`, `test_schemas.py`

| File | Tests | What they prove |
|---|---|---|
| `test_task_service.py` | 13 | Default status, ownership (list/get/update/delete), sort order, status filter, empty list, partial update, **FR-8** |
| `test_auth_service.py` | 9 | Password stored as a hash, duplicate email (any case), login token, same error for wrong email/password, bad/forged/expired tokens, deleted user |
| `test_schemas.py` | 8 | Edge validation: invalid email, short password, title empty/blank/too long, unknown status, empty update, null title |

Each test follows **Arrange → Act → Assert**:
```python
def test_done_task_cannot_move_back_to_todo(task_service):
    task = task_service.create_task(ALICE, TaskCreate(title="Shipped", status=TaskStatus.DONE))  # arrange
    with pytest.raises(InvalidStatusTransitionError):
        task_service.update_task(ALICE, task.id, TaskUpdate(status=TaskStatus.TODO))           # act + assert
```

**Uses:** `services/*`, `schemas/*`, `errors.py`, `domain.py`, `security/tokens.py`,
`tests/fakes.py`, `tests/conftest.py`.
**Used by:** pytest.

---

### 33. `postman/task-api.postman_collection.json`

**What it does:** **31 HTTP requests** that test the running API end to end,
against the real PostgreSQL. Every endpoint has its success case and at least one
failure case.

How the requests connect to each other (collection variables):
```text
Register (makes a fresh {{email}}) → Login (saves {{token}})
→ Create task (saves {{taskId}}) → Get / Update / Delete use {{taskId}}
Second user: Register + Login (saves {{token2}}) → tries to read/change {{taskId}} → 404
```
The collection's default auth is `Bearer {{token}}`; public requests override it with "No Auth".

**Uses:** the running API at `{{baseUrl}}` (`http://localhost:8000`).
**Used by:** Postman (Collection Runner).

---

## Part 6: Supporting files

| File | What it does | Connected to |
|---|---|---|
| `.gitignore` | Keeps `.env`, caches and editor files out of Git; `!.env.example` keeps the example in | Git |
| `.gitattributes` | Forces `*.sh` files to keep Linux line endings (LF) on Windows | `docker-entrypoint.sh`, Git |
| `api/app/__init__.py` (and the other empty `__init__.py` files) | Mark a folder as a Python **package** so `from app.services...` works | Python's import system |
| `README.md` | How to run, test and use the project | everyone |
| `docs/*` | Plan, architecture, mapping table, traceability, decision records, AI log, this walkthrough | reviewers |

---

## One request, start to finish

`PATCH /api/tasks/7` with body `{"status": "todo"}` on a task that is already `done`:

| # | File | What happens |
|---|---|---|
| 1 | (Docker) | Port 8000 on your machine is forwarded to the api container |
| 2 | uvicorn | Receives the HTTP request, hands it to the `app` from `main.py` |
| 3 | `api/middleware.py` | Starts the timer, calls `call_next` |
| 4 | FastAPI router | Matches `PATCH /api/tasks/{task_id}` → `update_task` in `routes/tasks.py` |
| 5 | `routes/tasks.py` | `task_id` = 7, checked against `TaskId` (1 … 2 147 483 647) |
| 6 | `dependencies.py` | `get_db_session` opens a Session; builds `UserRepository`, `AuthService` |
| 7 | `dependencies.py` → `security/tokens.py` | `get_current_user` reads the Bearer token; `decode_access_token` → user id |
| 8 | `repositories/user_repository.py` | `get_by_id` → `SELECT ... FROM users WHERE id = ...` → the user |
| 9 | `dependencies.py` | Builds `TaskRepository` (same Session) and `TaskService` |
| 10 | `schemas/task.py` | Body validated as `TaskUpdate` (`status` = `TaskStatus.TODO`; at least one field ✓) |
| 11 | `services/task_service.py` | `update_task` → `get_task` → `repositories/task_repository.py get_for_user(7, user.id)` → `SELECT ... WHERE id = 7 AND user_id = ...` |
| 12 | `services/task_service.py` | `task.status == DONE` and the new status is `TODO` → raises `InvalidStatusTransitionError` (`errors.py`) |
| 13 | `api/error_handlers.py` | `handle_app_error`: it's a `ConflictError` → **409** `{"success": false, "message": "A task that is done cannot be moved back to todo."}` |
| 14 | `api/middleware.py` | Logs `PATCH /api/tasks/7 409 8.4ms` |
| 15 | `dependencies.py` | `get_db_session`'s `finally` closes the Session |
| 16 | uvicorn → Docker → you | The 409 response arrives in Postman / Swagger |

---

## Who uses whom: full table

Taken from the actual `import` lines in the code.

| File | Uses (imports) | Used by (imported by) |
|---|---|---|
| `app/main.py` | `config`, `logging_config`, `db/session`, `security/passwords`, `security/tokens`, `api/middleware`, `api/error_handlers`, `api/routes/{health,auth,tasks}` | uvicorn |
| `app/config.py` | – | `main`, `scripts/seed` |
| `app/logging_config.py` | – | `main`, `scripts/seed` |
| `app/domain.py` | – | `db/models`, `schemas/task`, `services/interfaces`, `services/task_service`, `repositories/task_repository`, `routes/tasks`, `scripts/seed`, `tests/fakes`, `tests/test_task_service` |
| `app/errors.py` | – | `services/auth_service`, `services/task_service`, `repositories/user_repository`, `repositories/health_repository`, `security/tokens`, `api/dependencies`, `api/error_handlers`, `tests/test_*` |
| `app/db/session.py` | – | `main`, `scripts/seed` |
| `app/db/models.py` | `domain` | `repositories/task_repository`, `repositories/user_repository`, `alembic/env` |
| `app/security/passwords.py` | – | `main`, `scripts/seed` |
| `app/security/tokens.py` | `errors` | `main`, `scripts/seed`, `tests/conftest`, `tests/test_auth_service` |
| `app/api/middleware.py` | – | `main` |
| `app/api/error_handlers.py` | `errors` | `main` |
| `app/api/dependencies.py` | `errors`, `repositories/*`, `services/*` (incl. `interfaces`) | `routes/health`, `routes/auth`, `routes/tasks` |
| `app/api/routes/health.py` | `api/dependencies`, `schemas/common` | `main` |
| `app/api/routes/auth.py` | `api/dependencies`, `schemas/auth`, `schemas/common` | `main` |
| `app/api/routes/tasks.py` | `api/dependencies`, `domain`, `schemas/common`, `schemas/task` | `main` |
| `app/schemas/auth.py` | – | `routes/auth`, `services/auth_service`, `scripts/seed`, `tests/test_auth_service`, `tests/test_schemas` |
| `app/schemas/task.py` | `domain` | `routes/tasks`, `services/task_service`, `scripts/seed`, `tests/test_task_service`, `tests/test_schemas` |
| `app/schemas/common.py` | – | `routes/*` |
| `app/services/interfaces.py` | `domain` | `services/*`, `api/dependencies` |
| `app/services/auth_service.py` | `errors`, `schemas/auth`, `services/interfaces` | `api/dependencies`, `scripts/seed`, `tests/conftest`, `tests/test_auth_service` |
| `app/services/task_service.py` | `domain`, `errors`, `schemas/task`, `services/interfaces` | `api/dependencies`, `scripts/seed`, `tests/conftest`, `tests/test_task_service` |
| `app/services/health_service.py` | `services/interfaces` | `api/dependencies` |
| `app/repositories/user_repository.py` | `db/models`, `errors` | `api/dependencies`, `scripts/seed` |
| `app/repositories/task_repository.py` | `db/models`, `domain` | `api/dependencies`, `scripts/seed` |
| `app/repositories/health_repository.py` | `errors` | `api/dependencies` |
| `alembic/env.py` | `db/models` | `alembic` command |
| `scripts/seed.py` | `config`, `logging_config`, `db/session`, `domain`, `repositories/{user,task}`, `schemas/{auth,task}`, `security/{passwords,tokens}`, `services/{auth,task}` | `docker-entrypoint.sh` |
| `tests/fakes.py` | `domain` | `tests/conftest`, `tests/test_auth_service` |
| `tests/conftest.py` | `security/tokens`, `services/{auth,task}`, `tests/fakes` | all tests |

**Notice the direction:** routes depend on services, services depend on interfaces,
and repositories depend on models. Nothing in `services/` imports anything from
`api/` or `repositories/`. The business rules don't know how they are called or
where the data is stored, and that is what lets the tests replace the database
with fakes.
