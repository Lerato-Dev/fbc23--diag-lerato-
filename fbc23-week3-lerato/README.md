# FBC23 Week 3 Pt 1: Containerised Task API

The Week 1–2 task tracker's back end, rebuilt as a containerised REST API with
user accounts: **Python + FastAPI**, **PostgreSQL**, **Docker Compose**.
The Week 1–2 project (Express + SQLite + Next.js) lives in `../fbc23-diag-lerato/`;
this project keeps its layered structure and maps every idea across
(see [docs/03-mapping-table.md](docs/03-mapping-table.md)).

## Run it (only Docker needed)

```bash
cp .env.example .env
docker compose up --build
```

On Windows PowerShell, use `Copy-Item .env.example .env` for the first command.

When the log shows `Starting the API on port 8000...`:

| What | Where |
|---|---|
| API base URL | http://localhost:8000 |
| Interactive docs (Swagger UI) | http://localhost:8000/docs |
| Health check | http://localhost:8000/api/health |

On startup the container applies the database migrations and (with
`SEED_ON_STARTUP=true`, the default in `.env.example`) creates two demo users:

| Email | Password |
|---|---|
| `lerato@example.com` | value of `SEED_PASSWORD` in `.env` (`DemoPass123` by default) |
| `thabo@example.com` | same |

Before sharing the project, set your own `JWT_SECRET` in `.env`:
`python -c "import secrets; print(secrets.token_urlsafe(48))"`.

## Endpoints

| Method | Path | Auth | Success | Failures | FR |
|---|---|---|---|---|---|
| GET | `/api/health` | – | 200 | 503 DB unreachable | FR-9 |
| POST | `/api/auth/register` | – | 201 user (no password) | 400, 409 | FR-1 |
| POST | `/api/auth/login` | – | 200 `{access_token}` | 401 | FR-2 |
| POST | `/api/tasks` | Bearer | 201 task + `Location` | 400, 401 | FR-3 |
| GET | `/api/tasks?status=todo&limit=10&cursor=...` | Bearer | 200 one page (soonest due first) | 400, 401 | FR-4, NR-1 |
| GET | `/api/tasks/{id}` | Bearer | 200 | 401, 404 | FR-5 |
| PATCH | `/api/tasks/{id}` | Bearer | 200 | 400, 401, 404, 409 | FR-6, FR-8 |
| DELETE | `/api/tasks/{id}` | Bearer | 204 | 401, 404 | FR-7 |

Task fields: `title` (1–100 chars, required), `description` (optional),
`due_date` (`YYYY-MM-DD`, optional), `status` (`todo` | `in_progress` | `done`, default `todo`).
A `done` task cannot go back to `todo` (409).

The task list comes one page at a time (NR-1, [ADR-009](docs/decisions/ADR-009-cursor-pagination.md)):
`{ "items": [...], "total": 7, "limit": 3, "next_cursor": "eyJkIjo..." }`. To get the next page,
send the same request with `&cursor=<next_cursor>`. `next_cursor` is `null` on the last page.
`limit` is 1–50 (default 10); a bad `limit` or `cursor` is a 400.

Errors always look like:
```json
{ "success": false, "message": "Request validation failed.", "errors": { "title": "String should have at least 1 character" } }
```

### Quick try with curl

```bash
curl -s -X POST localhost:8000/api/auth/login -H "Content-Type: application/json" \
  -d '{"email":"lerato@example.com","password":"DemoPass123"}'
# copy access_token, then:
curl -s localhost:8000/api/tasks -H "Authorization: Bearer <token>"
```

## Tests

Two kinds of test (test plan: [docs/06-test-plan.md](docs/06-test-plan.md)):

| Kind | Where | Uses | How many |
|---|---|---|---|
| **Unit tests** | `api/tests/test_*.py` | the services with in-memory fakes (`tests/fakes.py`) and a fixed "today" (`tests/conftest.py`). No database, no network; they run in under a second. | 63 |
| **API tests** | `api/tests/api/` | the real app through FastAPI's `TestClient`, against a **real PostgreSQL** database built by the real migrations. They check routing, validation, status codes and the SQL. | 27 |

Many unit tests and fewer API tests: unit tests are fast and point at the exact
rule that broke; API tests are slower but are the only ones that run the real SQL.

### Run the tests on your machine (without Docker)

From the `api` folder, once:
```bash
python -m venv .venv
.venv\Scripts\activate          # Windows   (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
```

**Unit tests only** (no database needed):
```bash
pytest tests --ignore=tests/api -v
```

**Everything, with coverage.** The API tests need an empty PostgreSQL database that
the tests may wipe. Point `TEST_DATABASE_URL` at it, for example a throwaway container:
```bash
docker run -d --name taskapi-testdb -e POSTGRES_PASSWORD=test -p 5433:5432 postgres:17-alpine
set TEST_DATABASE_URL=postgresql+psycopg://postgres:test@localhost:5433/postgres   # Windows cmd
# PowerShell: $env:TEST_DATABASE_URL="postgresql+psycopg://postgres:test@localhost:5433/postgres"
# macOS/Linux: export TEST_DATABASE_URL=postgresql+psycopg://postgres:test@localhost:5433/postgres
pytest --cov
```
If `TEST_DATABASE_URL` is not set, the tests use that container when it is running, so
setting the variable is optional on your own machine. With no database at all, the API
tests are reported as **skipped** (with the reason), coverage falls below the minimum,
and the run fails on purpose.

**Shortcut on Windows.** After the `docker run` above has been done once, one command
from `api` sets `TEST_DATABASE_URL`, starts the test database if it is stopped, and runs
everything with coverage:
```powershell
.\scripts\test.ps1                      # extra pytest options can follow, e.g. --cov-report=html
```

### How the build runs the tests

`api/Dockerfile` has two stages:
1. **test**: installs a throwaway PostgreSQL inside the build, then runs
   `pytest --cov`. One failing test, or coverage below 80%, **fails the build**.
2. **runtime**: the image that serves the API. It copies a marker file that only
   exists if stage 1 passed, so Docker cannot build it without running the tests.

```bash
docker compose build api        # or: docker build -t task-api ./api
```
To see it fail: break any test (or the code it covers), build again, and the
build stops at stage 1 with the failing test in the output.

### Reading the coverage report

`pytest --cov` prints a table at the end of the run:
```
Name                              Stmts   Miss  Cover   Missing
app\services\task_service.py         46      0   100%
app\api\error_handlers.py            38      5    87%   59, 76-77, 86-87
TOTAL                               527     48    91%
```
- **Stmts**: lines of code that can run. **Miss**: lines no test ran. **Cover**: the percentage.
- **Missing**: the exact line numbers no test reached. Open the file at those lines to see what is untested.
- The last line says whether the **80% minimum** (`fail_under` in `api/.coveragerc`) was met.

**What is measured, and what is excluded** (`api/.coveragerc`): only the application
code in `app/` is measured. Excluded: `tests/` (the tests themselves), `alembic/`
(database migrations) and `scripts/seed.py` (demo data, not part of the running API).

### Week 3: run the tests inside the running container

**Service tests (pytest, with fakes: no database needed)**
```bash
docker compose exec api pytest -v
```
Week 3 had 30 tests: `TaskService` (13), `AuthService` (9), edge validation (8). They
all still pass, alongside the Week 4.2 tests. Inside the running container the API
tests report as skipped, because `TEST_DATABASE_URL` is not set there.

**Postman**: import `postman/task-api.postman_collection.json` and run the whole
collection with the Collection Runner (in order). 31 requests from Week 3: every
endpoint's success case plus at least one failure case, and 4 more for Week 4.2's
`/overdue` and `/summary` (35 in total). Change the `baseUrl` collection variable if
you changed `API_PORT`.

**Swagger UI**: `/docs`, for trying endpoints by hand.

### Break it on purpose

Each row: I broke the code in one small way, ran the tests, checked that the
expected test failed, then put the code back.

| What I broke | Test that failed | What I learned |
|---|---|---|
| NR-2 rule in `TaskService._reject_past_due_date`: `due_date < self.today` changed to `<=` | `test_create_task_due_today_is_accepted` | The "due today" boundary test is what protects `<` vs `<=`. Without it, a task due today would be wrongly rejected and no other test would notice. |
| Removed the `_reject_past_due_date` call from `TaskService.update_task` | `test_update_due_date_to_yesterday_is_rejected` | Testing only create is not enough: the same rule must be tested on every path that can set a due date. |
| NR-1: `TaskService.list_tasks` counted with `count_for_user(user_id, None)`, dropping the status filter | `test_total_counts_only_tasks_matching_the_status_filter` | Without the filter + pagination test, `total` would quietly count every task and the client would show too many pages. The other pagination tests use no filter, so none of them noticed. |
| NR-3: in `is_overdue`, `task.due_date < today` changed to `<=` | `test_a_task_due_today_is_not_overdue` | Only a test sitting exactly on the boundary (due **today**) can tell `<` from `<=`. Yesterday and tomorrow give the same answer either way. |
| NR-3: removed `and task.status != TaskStatus.DONE` from `is_overdue` | `test_only_unfinished_tasks_with_a_past_due_date_are_overdue` | S-7 includes a done task due yesterday on purpose; without it, finished work would be reported as late. |
| NR-4: copy-paste bug in `TaskService.summary`: `in_progress=statuses[TaskStatus.TODO]` | `test_counts_are_correct_and_the_statuses_add_up_to_the_total`, `test_summary_counts_only_the_signed_in_users_tasks` | S-10 uses a different count for each status (2, 1, 3). If every count were 1, this bug would have passed. |
| NR-4: counted overdue with its own rule (`due_date < today`) instead of `is_overdue()` | `test_counts_are_correct_and_the_statuses_add_up_to_the_total`, `test_overdue_count_agrees_with_the_overdue_list` | Two copies of one rule drift apart. The agreement test fails the moment the summary and the overdue list disagree. |

## Useful commands

| Task | Command |
|---|---|
| Logs (one line per request) | `docker compose logs -f api` |
| Stop (keeps data) | `docker compose down` |
| Stop and **delete the database** | `docker compose down -v` |
| Prove migrations rebuild from empty | `docker compose down -v && docker compose up --build` |
| Seed manually | `docker compose exec api python -m scripts.seed` |
| SQL shell | `docker compose exec db psql -U taskapi taskapi` |
| Show the migration SQL | `docker compose exec api alembic upgrade head --sql` |
| Test FR-9 failure (503) | `docker compose stop db`, then `GET /api/health` |

## Run Docker on Windows

### 1. Start Docker Desktop

Open Docker Desktop and wait until it is running.

### 2. Open the project folder

Open a PowerShell terminal in the project folder containing `docker-compose.yml`.

```powershell
cd "C:\Users\LERATO\Downloads\fbc23-diag-lerato-task-tracker\fbc23-week3-lerato"
```

### 3. Create the environment file

If `.env` does not exist, create it from the example:

```powershell
Copy-Item .env.example .env
```

### 4. Build and start the containers

```powershell
docker compose up --build
```

To run the containers in the background:

```powershell
docker compose up --build -d
```

Docker Compose builds the API image, starts the PostgreSQL and API containers, applies database migrations, and seeds demo data if enabled.

### 5. Check the containers

```powershell
docker compose ps
```

### 6. Open the API

- API base URL: http://localhost:8000
- Swagger UI: http://localhost:8000/docs
- Health check: http://localhost:8000/api/health

### Useful Docker commands

| Task | Command |
|---|---|
| View API logs | `docker compose logs -f api` |
| View all logs | `docker compose logs -f` |
| Stop containers | `docker compose down` |
| Run tests | `docker compose exec api pytest -v` |
| Start again | `docker compose up -d` |
| Rebuild after code changes | `docker compose up --build -d` |
| Stop and delete database data | `docker compose down -v` |

**Note:** `docker compose down -v` deletes the database volume and stored data. Use it only when you want to reset the database.

## Project structure

```text
fbc23-week3-lerato/
├── docker-compose.yml          api + db services, pgdata volume, healthcheck
├── .env.example                every setting, with safe placeholders (copy to .env)
├── .gitattributes              keeps *.sh with LF endings for Linux containers
├── api/
│   ├── Dockerfile              image for the API
│   ├── docker-entrypoint.sh    migrate → seed (optional) → uvicorn
│   ├── requirements.txt        pinned dependencies
│   ├── alembic.ini, alembic/   migrations (versions/0001_create_users_and_tasks.py)
│   ├── app/
│   │   ├── main.py             entry point: create_app() startup sequence
│   │   ├── config.py           settings from environment variables
│   │   ├── domain.py           TaskStatus enum
│   │   ├── errors.py           domain errors (no HTTP knowledge)
│   │   ├── api/
│   │   │   ├── routes/         health.py, auth.py, tasks.py
│   │   │   ├── dependencies.py Depends() wiring + get_current_user
│   │   │   ├── error_handlers.py  errors → JSON + status codes
│   │   │   └── middleware.py   request logging
│   │   ├── schemas/            Pydantic request/response models (validation at the edge)
│   │   ├── services/           business rules + interfaces (Protocols)
│   │   ├── repositories/       the only code that queries the database
│   │   ├── security/           Argon2 password hashing, JWT tokens
│   │   └── db/                 engine/session, ORM models
│   ├── scripts/seed.py         demo users and tasks
│   └── tests/                  pytest + in-memory fakes
├── postman/                    Postman collection
└── docs/
    ├── 01-plan-and-cut-list.md
    ├── 02-architecture.md      how every component is connected (diagrams)
    ├── 03-mapping-table.md     Express (Week 2) → FastAPI (Week 3)
    ├── 04-requirements-traceability.md  FR/NFR → code → test
    ├── 05-code-walkthrough.md  every file, in the order it runs, and how it connects
    ├── decisions/              ADR-001 … ADR-007
    └── ai-log.md
```

## Configuration

All settings come from environment variables (`.env` → Compose → container).
`.env` is git-ignored; `.env.example` is committed.

| Variable | Purpose |
|---|---|
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | Database credentials; also used to build `DATABASE_URL` for the API |
| `API_PORT` | Port on your machine (container always uses 8000) |
| `JWT_SECRET` | Token signing key, ≥ 32 characters (startup fails otherwise) |
| `JWT_ALGORITHM`, `JWT_EXPIRES_MINUTES` | Token settings (HS256, 60) |
| `LOG_LEVEL` | `INFO` by default |
| `SEED_ON_STARTUP`, `SEED_PASSWORD` | Demo data on startup and its password |

## Troubleshooting

- **Port 8000 already in use**: set `API_PORT=8001` in `.env` and use that port.
- **`/bin/sh^M: bad interpreter`**: the entrypoint got Windows line endings; the Dockerfile strips them, so rebuild with `docker compose build --no-cache api`.
- **Changed `POSTGRES_PASSWORD` and now auth fails**: PostgreSQL only reads it when the volume is first created. Run `docker compose down -v` to start fresh.

## Test commands (quick reference)

Run every command from the `api` folder, in PowerShell (Windows).

### 1. Start the test database

The API tests need a real PostgreSQL. When `TEST_DATABASE_URL` is not set, they use the
local test container `taskapi-testdb` (port 5433) if it is running, so after a reboot
this one command is all the set-up:

```powershell
cd fbc23-week3-lerato\api
docker start taskapi-testdb   # first time ever: see "Run the tests on your machine" above
```

### 2. Unit tests only (fakes, no database, under a second)

```powershell
.venv\Scripts\python -m pytest tests --ignore=tests/api -v
```

Expected: **48 passed**.

One requirement at a time:

```powershell
.venv\Scripts\python -m pytest tests/test_pagination.py -v   # NR-1
.venv\Scripts\python -m pytest tests/test_due_dates.py -v    # NR-2
.venv\Scripts\python -m pytest tests/test_overdue.py -v      # NR-3
.venv\Scripts\python -m pytest tests/test_summary.py -v      # NR-4
```

### 3. API tests only (real HTTP + real PostgreSQL)

```powershell
.venv\Scripts\python -m pytest tests/api -v
```

Expected: **23 passed**.

One requirement at a time:

```powershell
.venv\Scripts\python -m pytest tests/api/test_pagination_api.py -v        # NR-1
.venv\Scripts\python -m pytest tests/api/test_due_dates_api.py -v         # NR-2
.venv\Scripts\python -m pytest tests/api/test_overdue_summary_api.py -v   # NR-3, NR-4
```

With no database (no `TEST_DATABASE_URL` and `taskapi-testdb` stopped), the API tests are
**skipped**, not failed, and the coverage minimum then fails the full run.

### 4. All the tests

```powershell
.venv\Scripts\python -m pytest tests -v
```

Expected: **71 passed** (48 unit + 23 API).

### 5. Coverage

All tests with the coverage table in the terminal (overall % on the `TOTAL` line):

```powershell
.venv\Scripts\python -m pytest tests --cov --cov-report=term-missing
```

Only the files below 100%, worst first (coverage per file):

```powershell
.venv\Scripts\python -m pytest tests --cov --cov-report=term-missing:skip-covered
.venv\Scripts\python -m coverage report --sort=cover --skip-covered
```

The same report in the browser (red lines are not covered):

```powershell
.venv\Scripts\python -m pytest tests --cov --cov-report=html
start htmlcov\index.html
```

Coverage needs the test database: without it the API tests are skipped and coverage
falls below the 80% minimum, so the run fails.

### 6. The build (runs all the tests and coverage inside Docker)

From the `fbc23-week3-lerato` folder:

```powershell
docker build -t task-api ./api
```
# Before
overdue=sum(1 for t in tasks if is_overdue(t, self.today)),
# Break it: write the rule again and forget "not done"
overdue=sum(1 for t in tasks if t.due_date is not None and t.due_date < self.today),

	Summary	84	if is_overdue(t, self.today) → if t.due_date is not None and t.due_date < self.today	pytest tests/test_summary.py -v	test_overdue_count_agrees_with_the_overdue_list

   	Overdue	29	due_date < today → <=	pytest tests/test_overdue.py -v	test_a_task_due_today_is_not_overdue

      Due date (today)	126	due_date < self.today → <=	pytest tests/test_due_dates.py -v	test_create_task_due_today_is_accepted

      Pagination (empty last page)	61	len(rows) <= limit → <	pytest tests/test_pagination.py -v	test_a_full_last_page_has_no_next_cursor