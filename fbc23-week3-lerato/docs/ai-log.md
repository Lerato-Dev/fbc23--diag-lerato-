# AI log

The brief: *each day, write a few lines on what you used AI for, what you
accepted, and what you changed or rejected. Code you cannot explain will not count.*

Keep this honest and in your own words. Before review, make sure you can explain
every file listed in [02-architecture.md §4](02-architecture.md#4-every-file-and-what-it-is-connected-to)
without the AI open. The questions under "Explain-it checklist" are a good test.

---

## 2026-11-28 (Sat), project scaffold

**Used AI (Claude Code) for:** reading the Week 3 brief and turning it into a plan
and cut list; generating the first version of the FastAPI project (layers, Docker,
Alembic migration, seed script, tests, Postman collection) modelled on my Week 2
Express structure; drafting the architecture, mapping table and decision records.

**Accepted:**
- Same three layers as Week 2 (routes → services → repositories), with services depending on Protocols so tests can pass fakes.
- Argon2id (`argon2-cffi`) over passlib/bcrypt (see ADR-004).
- Overriding FastAPI's 422 to the 400 the spec asks for.

**Changed / rejected:**
- Testing found that the health check *hung* when the database was unreachable instead of returning 503. Added a 3-second `connect_timeout` to the engine.
- Rejected async SQLAlchemy: more concepts, no benefit at this size (ADR-003).
- Rejected a separate dev Docker image for pytest (ADR-007).

**Still to do myself:** run `docker compose up --build` on my machine (Docker was not installed where the code was generated), run the Postman collection against real PostgreSQL, and walk through each file until I can explain it.

---

## 2026-12-09 (Wed), cursor pagination after the review

**Used AI (Claude Code) for:** explaining how my offset pagination works line by line
and how cursor pagination differs; a comparison document; then converting
`GET /api/tasks` from `offset` to a cursor, tests first (ADR-009).

**Accepted:**
- Cursor = last task's `due_date` + `id`, base64 JSON, decoded at the route so a bad one is a 400 in our usual error shape.
- Two SQL conditions for "comes after the cursor", because `due_date > NULL` is never true.
- Fetching `limit + 1` rows to know whether another page exists.

**Changed / rejected:**
- Kept `total` instead of dropping it: other API tests and the test plan rely on it.
- Rejected signing the cursor: every query still filters by `user_id`, so an edited cursor reaches nothing new.
- Rejected a "previous page" cursor: no requirement asks for it (YAGNI).

**Still to do myself:** walk through `_comes_after` in `task_repository.py` and the
O-11 tests until I can explain the NULL case without notes.

---

## YYYY-MM-DD

**Used AI for:**

**Accepted:**

**Changed / rejected:**

---

## Explain-it checklist (answer without AI before Wednesday)

1. What happens, in order, between `docker compose up` and the first request being served?
2. Why does `depends_on` need `condition: service_healthy`?
3. Where is the only SQL in the project, and how would you prove it?
4. Walk through `Depends` for `POST /api/tasks`: which functions run, in what order, and how many Sessions are created?
5. Why does a service raise `NotFoundError` instead of returning a 404?
6. Why is another user's task a 404 and not a 403?
7. What is inside a JWT here, and what stops someone forging one?
8. Why does login hash the password even when the email does not exist?
9. What does Alembic store in `alembic_version`, and why can migrations run on every start?
10. What does `exclude_unset=True` do in `update_task`, and what would break without it?
11. How do the fakes in `tests/fakes.py` get into `TaskService` without changing its code?
12. What happens to the data on `docker compose down` vs `docker compose down -v`?
