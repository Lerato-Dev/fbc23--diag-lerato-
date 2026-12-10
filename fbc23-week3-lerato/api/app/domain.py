"""Domain values shared by every layer (schemas, services, repositories, models)."""

from enum import StrEnum

# NR-1: page sizes for GET /api/tasks. The maximum stops one request from asking
# the database for every task a user has.
DEFAULT_PAGE_LIMIT = 10
MAX_PAGE_LIMIT = 50

# The largest value of PostgreSQL's INTEGER, the type of tasks.id. An id from the URL
# or a cursor is checked against it, so a huge number is a 400, not a database error.
MAX_TASK_ID = 2_147_483_647


class TaskStatus(StrEnum):
    TODO = "todo"
    IN_PROGRESS = "in_progress"
    DONE = "done"
