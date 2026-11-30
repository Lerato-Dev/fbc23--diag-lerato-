# Requirements traceability

Every numbered requirement, where it is implemented, and what proves it.
Paths are relative to `api/`. "PM" = Postman collection request name.

## Functional requirements

| ID | Requirement | Implemented in | Proved by |
|---|---|---|---|
| FR-1 | Register; hash password; 201 without password; 400 invalid email / password < 8; 409 duplicate | `schemas/auth.py RegisterRequest`, `services/auth_service.py register`, `security/passwords.py`, `repositories/user_repository.py create`, `routes/auth.py register` | `test_register_stores_a_hash_not_the_password`, `test_register_rejects_duplicate_email_ignoring_case`, `test_register_rejects_bad_input`; PM "FR-1 Register - 201 / 409 / 400" |
| FR-2 | Sign in → 200 token; 401 same message for wrong email or password | `schemas/auth.py LoginRequest`, `auth_service.login`, `security/tokens.py`, `errors.InvalidCredentialsError` | `test_login_returns_a_token_for_the_right_user`, `test_wrong_password_and_unknown_email_give_the_same_error`; PM "FR-2 Login - 200 / 401 wrong password / 401 unknown email" |
| FR-3 | Create task; title 1–100; optional description/due date; status enum default todo; 201 + `Location`; 400 per field; 401 | `schemas/task.py TaskCreate`, `task_service.create_task`, `routes/tasks.py create_task` | `test_create_task_defaults_status_to_todo`, `test_task_title_must_be_1_to_100_characters`, `test_task_status_must_be_a_known_value`; PM "FR-3 Create - 201 with Location / 400 / 401 ×2" |
| FR-4 | List own tasks, optional status filter, soonest due first; empty list OK; 400 unknown status; 401 | `task_repository.list_for_user` (`ORDER BY due_date ASC NULLS LAST`), `routes/tasks.py list_tasks` (`TaskStatus` query param) | `test_list_returns_only_the_users_own_tasks`, `test_list_orders_by_soonest_due_date_with_undated_last`, `test_list_filters_by_status`, `test_list_is_empty_when_user_has_no_tasks`; PM "FR-4 List - …" ×4 |
| FR-5 | Get one own task; 404 missing or other user's; 401 | `task_repository.get_for_user` (filters by `user_id`), `task_service.get_task` | `test_get_another_users_task_raises_not_found`, `test_get_missing_task_raises_not_found`; PM "FR-5 Get - 200 / 404 ×2 / 401" |
| FR-6 | Partial update; 200; 400; 401; 404; 409 on FR-8 | `schemas/task.py TaskUpdate` (≥ 1 field, no null title/status), `task_service.update_task` (`exclude_unset`) | `test_partial_update_changes_only_the_fields_sent`, `test_update_another_users_task_raises_not_found`, `test_update_needs_at_least_one_field`, `test_update_cannot_null_the_title`; PM "FR-6 Update - …" ×4 |
| FR-7 | Delete; 204; 401; 404 | `task_service.delete_task`, `routes/tasks.py delete_task` | `test_delete_removes_the_task`, `test_delete_another_users_task_raises_not_found`; PM "FR-7 Delete - 204 / 404 ×2 / 401" |
| FR-8 | done → todo is a 409 with a clear message | `task_service.update_task`, `errors.InvalidStatusTransitionError` | `test_done_task_cannot_move_back_to_todo`, `test_done_task_can_move_to_in_progress`; PM "FR-8 Update - 409 done back to todo" |
| FR-9 | Health: 200 if DB reachable, 503 if not | `repositories/health_repository.py ping` (`SELECT 1`), `services/health_service.py`, `routes/health.py`, 3 s connect timeout in `db/session.py` | PM "FR-9 Health - 200"; manual: `docker compose stop db` then `GET /api/health` → 503 |

## Non-functional requirements

| Requirement | Implemented in | How to check |
|---|---|---|
| Every endpoint except register, sign in, health needs a valid token → 401 | `CurrentUser` parameter on every route in `routes/tasks.py`; `dependencies.get_current_user`; `tokens.decode_access_token` | `test_invalid_tokens_are_rejected` (garbage, wrong signature, expired), `test_token_for_deleted_user_is_rejected`; PM 401 cases |
| A user only sees and changes their own tasks | Every `TaskRepository` query filters by `user_id`; other users' tasks are 404 | Ownership tests above; PM "… another user's task" ×4 and "empty list for other user" |
| No internal error detail reaches the client; details logged | `error_handlers.handle_unexpected_error` (generic message, `logger.exception`) ; `HealthRepository` logs DB error, returns generic message | Simulated fault returned only "An unexpected error occurred…" while the traceback appeared in the log |
| Each request logged with method, path, status, duration | `api/middleware.py log_requests` | `docker compose logs api` → `INFO [app.requests] POST /api/tasks 201 12.3ms` |
| Schema created by migrations that work on a fresh DB | `alembic/versions/0001_*`, run by `docker-entrypoint.sh` on every start | `docker compose down -v && docker compose up --build` → tables rebuilt, no manual step |
| Seed script: two users and a few tasks | `scripts/seed.py` (idempotent) | Sign in as `lerato@example.com` / `thabo@example.com` with `SEED_PASSWORD` |
| All config from env vars; `.env.example` committed, `.env` not | `app/config.py`, `docker-compose.yml`, `.gitignore` | `git check-ignore .env` prints `.env` |

## Rules and restrictions

| Rule | How it is met |
|---|---|
| Layers separate; no SQL outside data access | Queries (`select`, `text`, `add`, `commit`) appear only in `app/repositories/`. `grep -rln sqlalchemy app/` lists `app/db/` (engine, models), `app/repositories/`, and `app/api/dependencies.py`, which only uses the `Session` type to open and close one session per request and runs no queries. Services and routes never import SQLAlchemy. |
| Dependencies passed in | Services take collaborators in `__init__`; wiring only in `dependencies.py`, `main.py`, `seed.py`, `tests/conftest.py` |
| Validation at the edge | Pydantic schemas on every body/query/path parameter; services receive already-valid objects |
| ≥ 6 service tests with fakes, pytest | 22 service tests + 8 schema tests, `tests/fakes.py` |
| Postman: every endpoint success + ≥ 1 failure | `postman/task-api.postman_collection.json` (31 requests) |
| AI log | `docs/ai-log.md` |
| Git: branches, PRs, ≥ 3 commits/day, no secrets in history | `.env` ignored; only placeholders in `.env.example`; see plan for branch names |
