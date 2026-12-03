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
| S-1 | NR-1 | Unit + API | 7 tasks, `limit=3`, `offset=3` | Page 2 returns tasks 4, 5, 6 in due-date order, and `total` is 7 |
| S-2 | NR-1 | Unit | `offset` past the end | Empty list, correct `total`, no error |
| S-3 | NR-1 | API | `limit=0`, `limit=51`, `offset=-1` | Each returns 400 with a clear message |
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
| O-2 | NR-1 | Unit | `status=done` together with `limit`/`offset` | `total` counts only the filtered tasks, not all of them. Catches counting before filtering. |
| O-3 | NR-3 | Unit | A todo task due **today** | It is **not** overdue. Catches `<=` written where `<` was meant. |
| O-4 | NR-2 | Unit | Update a task's due date to yesterday | Rejected. Catches checking only on create and forgetting update. |
| O-5 | NR-4 | Unit | Alice's summary when Bob also has tasks | Bob's tasks are not counted in Alice's numbers. |
| O-6 | NR-1 | API | `limit=abc` | Wrong type returns 400, not 500. |
| O-7 | NR-3/4 | API | `/overdue` and `/summary` with no token | 401 - the new endpoints are protected like the old ones. |

## Progress

| Done (unit) | File |
|---|---|
| S-4, S-5, S-6, O-4, unchanged past date allowed | `api/tests/test_due_dates.py` |
| S-1, S-2, O-2, default page size | `api/tests/test_pagination.py` |
| S-7, S-8, O-3, most overdue first | `api/tests/test_overdue.py` |
| S-9, S-10, O-5, overdue count agrees with overdue list | `api/tests/test_summary.py` |

| Done (API, real PostgreSQL) | File |
|---|---|
| S-4, S-5, S-6, O-4, wrong date format | `api/tests/api/test_due_dates_api.py` |
| S-1 (real SQL), S-3, O-1, O-6, O-2 | `api/tests/api/test_pagination_api.py` |
| S-7, S-8, S-9, S-10 + O-5, O-7, another user's task, health | `api/tests/api/test_overdue_summary_api.py` |

Still to do: the extra scenario given on the day.

## Break it on purpose (planned)

| Code I will break | Test I expect to fail |
|---|---|
| Overdue check `due_date < today` changed to `<=` | O-3 |
| Remove the past-due-date check from `update_task` | O-4 |

Results go in the README table once done.
