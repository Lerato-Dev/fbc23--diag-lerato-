# Mapping table: Week 2 (Express) → Week 3 (FastAPI)

The same ideas, in a different tool. Week 2 file paths refer to
`fbc23-diag-lerato/api/src/`; Week 3 paths refer to `fbc23-week3-lerato/api/`.

| Concept | Week 2 (Express) | Week 3 (FastAPI) |
|---|---|---|
| **Entry point** | The `start` script launches `server.ts` | `docker-entrypoint.sh` runs `uvicorn app.main:app`. Uvicorn imports `app/main.py` and serves the `app` object that `create_app()` returns. |
| **Startup sequence** | Config, create app, middleware, routes, listen | Same order inside `create_app()`: `get_settings()` (config) → `configure_logging` → engine, password hasher, token service → `FastAPI(...)` → `app.middleware("http")(log_requests)` → `register_error_handlers` → `include_router(...)`. Uvicorn then listens on port 8000. Before all of it, the entrypoint runs `alembic upgrade head`. |
| **Middleware** | `app.use(...)`, in order | `app.middleware("http")(log_requests)` in `app/api/middleware.py`. The function receives the request and `call_next`; code before `call_next` runs on the way in, code after it on the way out (we time and log there). Middleware added later wraps earlier middleware. |
| **Routing** | `router.post("/orders", ...)` | `APIRouter(prefix="/api/tasks")` with decorators: `@router.post("")`, `@router.get("/{task_id}")`, `@router.patch(...)`, `@router.delete(...)` in `app/api/routes/*.py`, attached with `app.include_router(...)`. Path parameters are typed (`task_id: int`) and converted automatically. |
| **Request validation** | Zod schema | Pydantic models in `app/schemas/*.py`. Declaring `data: TaskCreate` in a route makes FastAPI parse and validate the JSON body before the function runs. Query and path params are validated from their type hints (`TaskStatus`, `Path(ge=1)`). Failures raise `RequestValidationError`; our handler turns them into a 400 with one message per field (FastAPI's default would be 422). |
| **Dependency injection** | Constructor arguments, wired at startup | Still constructor arguments (`TaskService(tasks)`, `AuthService(users, hasher, tokens)`), but wired **per request** by FastAPI's `Depends` in `app/api/dependencies.py`. Long-lived objects are created once in `create_app()` and kept on `app.state`. See [architecture §7](02-architecture.md#7-dependency-injection-step-by-step). |
| **Configuration** | `.env` and environment variables | Environment variables read and **validated** by `pydantic-settings` (`app/config.py`). In Docker, Compose takes them from `.env` and passes them into the container. `.env.example` is committed, `.env` is not. |
| **Error handling** | Error middleware with `next(err)` | Raise an exception anywhere (service, repository, dependency). Handlers registered with `app.add_exception_handler(...)` in `app/api/error_handlers.py` turn it into JSON. Matching is by exception class, so registration order does not matter the way `app.use(errorHandler)` had to be last. Unknown errors → safe 500, traceback logged. |
| **Database access** | Repository layer (`models/taskModel.ts`, raw SQL with better-sqlite3) | Repository classes in `app/repositories/` using SQLAlchemy 2.0 (`select(Task).where(...)`), the only code that touches the database. Schema created by **Alembic migrations** instead of `CREATE TABLE IF NOT EXISTS` at startup. PostgreSQL instead of SQLite. |

## Other things that carried over

| Idea | Week 2 | Week 3 |
|---|---|---|
| Layers | routes → controllers → services → models | routes (thin, like controllers) → services → repositories |
| "Only one file has SQL" | `taskModel.ts` | `app/repositories/*` |
| JSON error shape | `{ success: false, message }` | `{ success: false, message, errors? }` |
| 404 for unknown routes in JSON | catch-all `app.use((req,res) => 404)` | `StarletteHTTPException` handler |
| Body size / bad JSON → 400 | `entity.parse.failed` in errorHandler | `json_invalid` in `handle_validation_error` |
| API docs | swagger-jsdoc comments → `/api-docs` | generated automatically from type hints → `/docs` (Swagger UI) and `/openapi.json` |
| Health check | `GET /` returns "running" | `GET /api/health` actually queries the database (FR-9) |

## What is genuinely new

- **Users and authentication**: Week 2 had no accounts. Passwords are hashed with Argon2id; sign-in returns a JWT; `get_current_user` guards every task route; every query is scoped by `user_id`.
- **Containers**: the API and the database run in Docker; one command brings both up.
- **Migrations**: the schema is versioned code, rebuilt identically on any empty database.
- **Tests with fakes**: Week 2 tested through the browser (Cypress). Week 3 tests the service layer directly with in-memory repositories, which is only possible because the services receive their repositories instead of importing them.
