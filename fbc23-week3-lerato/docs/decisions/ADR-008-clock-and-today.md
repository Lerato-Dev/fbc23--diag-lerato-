# ADR-008: What "today" means, and how the clock is passed in

**Status:** accepted

## Context
NR-2 (no past due dates) and NR-3/NR-4 (overdue tasks) all compare a due date with
"today". Two questions need an answer:

1. Whose "today"? The server's local date and UTC can differ for part of the day.
   South Africa is UTC+2, so between 00:00 and 02:00 local time the local date is
   already tomorrow while UTC is still today.
2. How do tests control "today"? If the service read the clock itself, a test such
   as "a task due yesterday is rejected" would depend on the day it runs, and the
   midnight edge could never be tested on purpose.

## Decision
- **"Today" is the current date in UTC.** It is the same on every machine and in the
  Docker container (which runs in UTC), so the API, the seed script and the tests
  agree.
- The real clock is read in **one place only**: `app/clock.py` (`utc_today()`).
- `TaskService` receives `today: date` in its constructor. It never reads the clock.
- In the API, `get_today()` in `app/api/dependencies.py` is a FastAPI dependency.
  The service is built per request, so each request gets the date at that moment.
  API tests replace it with `app.dependency_overrides[get_today]`.
- Unit tests pass a fixed `TODAY = date(2026, 12, 2)` from `tests/conftest.py`.
- "In the past" means **strictly earlier** than today. A task due today is allowed,
  and is not overdue.

## Consequences
- + Tests give the same result on any day; the "due today" boundary is testable.
- + One obvious place to look for time handling.
- − A user in South Africa creating a task between 00:00 and 02:00 local time with
  yesterday's (UTC) date gets the result for UTC's "today", not theirs. Acceptable:
  the API has no per-user time zone, and adding one is out of scope (YAGNI).
- − Every place that builds a `TaskService` must pass `today` (the API dependency,
  the seed script and the test fixture).
