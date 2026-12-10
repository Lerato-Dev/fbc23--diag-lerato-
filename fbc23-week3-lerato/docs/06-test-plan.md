# 06 - Test plan (Week 4.2)

Written **before** the code, as the brief and the Cloud23 Development Standards
(Planning, Testing) ask. It will change as I go; the final version is what I bring
to the walkthrough.

## How the tests are split

| Level | Where | What it uses | Why |
|---|---|---|---|
| **Unit** (many) | `api/tests/unit/` | `TaskService` / `AuthService` with fakes from `tests/fakes.py`, and a fixed "today" | Fast (milliseconds), no Docker. Tests the business rules only. When one fails, it points at one rule. |
| **API** (fewer) | `api/tests/api/` | FastAPI `TestClient` + a real PostgreSQL test database | Checks what unit tests cannot: routes, query-parameter validation, status codes, real SQL ordering and counting. |

This is the test pyramid: many unit tests, fewer API tests (Standards, Testing).

**Rules every test follows**

- Arrange - Act - Assert.
- Sets up its own data. No test relies on another having run first; the suite passes in any order and on a second run.
- Checks behaviour and results, not "a fake was called".
- "Today" is fixed at **2026-12-02** in tests, passed in as a dependency, so a test gives the same answer on any day.

## Specified scenarios (from the brief)

| ID | Req | Level | Test | What it proves |
|---|---|---|---|---|
| S-1 | NR-1 | Unit + API | 7 tasks, `limit=3`, then `cursor=<next_cursor from page 1>` | Page 2 returns tasks 4, 5, 6 in due-date order, and `total` is 7. (The brief says `offset=3`; changed to a cursor by ADR-009.) |
| S-2 | NR-1 | Unit + API | Follow `next_cursor` until it is null | Every task appears exactly once, and the last page has `next_cursor: null`. (Replaces "`offset` past the end": a cursor client never asks past the end.) |
| S-3 | NR-1 | Unit + API | `limit=0`, `limit=51`, a cursor that is not ours, a cursor with wrong fields | Each returns 400 with a clear message naming the field. (`offset=-1` no longer exists.) |
| S-4 | NR-2 | Unit + API | Create a task due yesterday | Rejected (400) |
| S-5 | NR-2 | Unit + API | Create a task due today | Accepted (201) - today is not "in the past" |
| S-6 | NR-2 | Unit | Change only the title of a task already overdue | Allowed (200) - the old due date is not re-checked |
| S-7 | NR-3 | Unit | done+yesterday, todo+yesterday, tomorrow, no date | Only the todo task due yesterday is overdue |
| S-8 | NR-3 | Unit + API | Alice and Bob both have overdue tasks | Each sees only their own |
| S-9 | NR-4 | Unit + API | Summary for a user with no tasks | All counts are 0, not an error |
| S-10 | NR-4 | Unit | Tasks in every status | Each count is right, and todo + in_progress + done = total |

## My own scenarios

| ID | Req | Level | Test | What it proves / bug it would catch |
|---|---|---|---|---|
| O-1 | NR-1 | API | `limit=1` and `limit=50` | The exact boundaries are accepted. Catches `<` written where `<=` was meant. |
| O-2 | NR-1 | Unit + API | `status=done` together with `limit` | `total` counts only the filtered tasks, not all of them. Catches counting before filtering. |
| O-3 | NR-3 | Unit | A todo task due **today** | It is **not** overdue. Catches `<=` written where `<` was meant. |
| O-4 | NR-2 | Unit | Update a task's due date to yesterday | Rejected. Catches checking only on create and forgetting update. |
| O-5 | NR-4 | Unit | Alice's summary when Bob also has tasks | Bob's tasks are not counted in Alice's numbers. |
| O-6 | NR-1 | API | `limit=abc` | Wrong type returns 400, not 500. |
| O-7 | NR-3/4 | API | `/overdue` and `/summary` with no token | 401 - the new endpoints are protected like the old ones. |
| O-9 | NR-1 | Unit | Exactly two full pages (6 tasks, `limit=3`) | Page 2 has `next_cursor: null`. Catches building a cursor whenever the page is full, which would send the client to an empty page. |
| O-10 | NR-1 | Unit + API | A task due today is added after page 1 is read | Page 2 is still tasks 4, 5, 6, with no repeat. This is the bug cursors fix: with offset, Task 3 appeared twice. |
| O-11 | NR-1 | Unit + API | 3 dated + 3 undated tasks, `limit=2` | Pages cross from dated to undated tasks with none lost. Catches `due_date > NULL` in the SQL, which is never true. |
| O-12 | NR-1 (ADR-009) | API | A due date changes after page 1's cursor was sent (on another device, say): the cursor's own task is deleted, the cursor's task is moved later, an unseen task is moved before the cursor | The cursor still works (200, not 404). Only the task that moved is shown twice or missed in that scroll; no other task is repeated or skipped. Documents a known limit, see ADR-009. |
| O-8 | NR-2 (ADR-008) | Unit | Real clock frozen at 23:30 UTC, when South Africa is already on the next day | "Today" is the UTC date. Catches `datetime.now()` (local time) written where `datetime.now(UTC)` was meant, which would reject tasks due "today" late at night. |

## Progress

| Done (unit) | File |
|---|---|
| S-4, S-5, S-6, O-4, unchanged past date allowed | `api/tests/test_due_dates.py` |
| S-1, S-2, O-2, O-9, O-10, O-11, default page size, no tasks | `api/tests/test_pagination.py` |
| S-3 (cursor decoding and the 400 for a broken cursor) | `api/tests/test_cursor.py` |
| S-7, S-8, O-3, most overdue first | `api/tests/test_overdue.py` |
| S-9, S-10, O-5, overdue count agrees with overdue list | `api/tests/test_summary.py` |
| O-8 | `api/tests/test_clock.py` |

| Done (API, real PostgreSQL) | File |
|---|---|
| S-4, S-5, S-6, O-4, wrong date format | `api/tests/api/test_due_dates_api.py` |
| S-1, S-2, O-10, O-11 (real SQL), S-3, O-1, O-6, O-2, O-12 | `api/tests/api/test_pagination_api.py` |
| S-7, S-8, S-9, S-10 + O-5, O-7, another user's task, health | `api/tests/api/test_overdue_summary_api.py` |

Still to do: the extra scenario given on the day.

## Break it on purpose (planned)

| Code I will break | Test I expect to fail |
|---|---|
| Overdue check `due_date < today` changed to `<=` | O-3 |
| Remove the past-due-date check from `update_task` | O-4 |

Results go in the README table once done.
