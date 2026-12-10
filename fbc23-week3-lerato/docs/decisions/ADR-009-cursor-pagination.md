# ADR-009: Cursor pagination for GET /api/tasks

**Status:** accepted (replaces the `limit`/`offset` paging first built for NR-1)

## Context
NR-1 was first built with offset paging: `?limit=10&offset=20` ran
`ORDER BY due_date ASC NULLS LAST, id ASC LIMIT 10 OFFSET 20`. The review
recommended cursors instead, for two reasons:

1. **Wrong results when tasks change between requests.** A new task that sorts near
   the top pushes every task down one place, so the last task of page 1 shows up
   again on page 2. A deleted task does the opposite, and one task is never shown.
2. **Deep pages get slower.** `OFFSET 10000` still makes PostgreSQL read and throw
   away 10,000 rows.

## Decision
- The client sends `?cursor=<next_cursor from the previous page>` instead of `offset`.
  No cursor means the first page. `limit` keeps its rules (1-50, default 10).
- The response is `{items, total, limit, next_cursor}`. `next_cursor` is `null` on
  the last page.
- The cursor holds the `due_date` and `id` of the last task on the page, as base64
  of JSON, so it is a short, URL-safe string the client copies without reading.
  Encoding and decoding live in `app/api/cursor.py`.
- The SQL asks for tasks that sort **after** the cursor task, in the same order as
  before. Because any comparison with NULL is never true, there are two conditions
  (`_comes_after` in `task_repository.py`):
  - cursor with a due date: due later, **or** same day with a bigger id, **or** no due date;
  - cursor with no due date: no due date **and** a bigger id.
- The service asks the repository for `limit + 1` rows. If the extra row comes back
  there is another page; only `limit` rows are returned.
- A cursor that cannot be decoded, or holds a bad date or id, is a **400** with
  `errors.cursor`, the same shape as a bad `limit` (ADR-006).
- **`total` is kept**, still from `count_for_user`. The client uses it to show how many
  tasks there are, and the overdue and due-date API tests rely on it.

## Consequences
- + A task added or deleted between requests no longer repeats or hides a task.
- + Each page starts at the cursor instead of skipping rows, so deep pages stay fast
  once the table is large (an index on `(user_id, due_date, id)` would help then;
  not added now, YAGNI at this size).
- − The client can only go to the next page. It cannot jump to page 5, and there is
  no "previous" cursor. Not needed by any requirement.
- − The brief's NR-1 scenarios (S-1 to S-3) were written for `offset`. They are
  rewritten for cursors in `docs/06-test-plan.md`, with a note on each.
- − `?offset=` is now ignored instead of rejected, so an old client gets page 1.
- − Still two queries per page (the page and the count), because `total` is kept.
- − A due date that changes while the client is paging (on another device, say) can
  make **that one task** show twice or be missed in that scroll. The cursor holds the
  due date and id the last task had when the page was sent, not a link to the task,
  so page 2 starts at that old position: a task moved from before it to after it is
  shown again, and a task moved from after it to before it is skipped. No other task
  is repeated or skipped, and the cursor keeps working even if its task is deleted
  (O-12). Offset had the same problem, and worse: one moved task shifted every task
  after it, so an unrelated task repeated or went missing. Accepted: no pagination
  over a sort key that users can edit avoids it without a saved snapshot of the list,
  which is not worth the cost here. The client reloads from page 1 after an edit (or
  pull to refresh) to see the new order.
- − A cursor is not signed. Editing one only moves within the user's own tasks,
  because every query still filters by `user_id`, so signing it is not worth the code.
