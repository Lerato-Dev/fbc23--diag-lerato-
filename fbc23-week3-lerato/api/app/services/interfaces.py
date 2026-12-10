"""The contracts the services depend on.

A Protocol describes "anything with these methods". The services are written
against these contracts, not against SQLAlchemy or Argon2 directly, so:
  * in the running API, the real classes (app/repositories, app/security) are passed in;
  * in the tests, small in-memory fakes (tests/fakes.py) are passed in instead.
That is what "dependencies are passed in, not created inside the classes that use them" buys us.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any, Protocol

from app.domain import TaskStatus


class UserRecord(Protocol):
    id: int
    email: str
    password_hash: str


class TaskRecord(Protocol):
    id: int
    user_id: int
    title: str
    description: str | None
    due_date: date | None
    status: TaskStatus


class UserRepositoryProtocol(Protocol):
    def get_by_id(self, user_id: int) -> UserRecord | None: ...
    def get_by_email(self, email: str) -> UserRecord | None: ...
    def create(self, *, email: str, password_hash: str) -> UserRecord: ...


@dataclass(frozen=True)
class TaskCursor:
    """NR-1 (ADR-009): where a page stopped, as the sort values of its last task.

    The next page starts right after this task. Both values are needed: many tasks
    can share a due date (or have none), and id is what makes each position unique.
    """

    due_date: date | None
    id: int


@dataclass(frozen=True)
class TaskPage:
    """NR-1: one page of tasks, how many tasks match in total, and where the next page starts.

    next_cursor is None on the last page, which is how the client knows to stop.
    """

    items: Sequence[TaskRecord]
    total: int
    next_cursor: TaskCursor | None


@dataclass(frozen=True)
class TaskSummary:
    """NR-4: how many of the user's tasks are in each status, how many are overdue, and the total.

    overdue is not a fourth status: an overdue task is also counted under todo or
    in_progress, so todo + in_progress + done == total, and overdue is extra.
    """

    todo: int
    in_progress: int
    done: int
    overdue: int
    total: int


class TaskRepositoryProtocol(Protocol):
    """Followed by TaskRepository (PostgreSQL) and FakeTaskRepository (tests/fakes.py).

    Every method takes user_id, so no caller can reach another user's tasks by accident.
    """

    # NR-1: up to `limit` tasks sorted soonest due date first, starting after the task
    # `after` points to (from the first task when it is None). Keyword-only, so the
    # page size cannot be passed where the cursor was meant.
    def list_for_user(
        self, user_id: int, status: TaskStatus | None, *, limit: int, after: TaskCursor | None
    ) -> Sequence[TaskRecord]: ...

    # NR-1: how many tasks match the same filter as list_for_user, ignoring the page,
    # so the client can work out how many pages there are.
    def count_for_user(self, user_id: int, status: TaskStatus | None) -> int: ...

    # NR-3/NR-4: every task, unpaged and unsorted. The service applies the "overdue"
    # rule itself, so unit tests test the real rule rather than a copy in the fake.
    def list_all_for_user(self, user_id: int) -> Sequence[TaskRecord]: ...

    # Takes user_id as well as task_id: another user's task comes back as None,
    # which the service reports as "not found".
    def get_for_user(self, task_id: int, user_id: int) -> TaskRecord | None: ...

    def create(
        self,
        *,
        user_id: int,
        title: str,
        description: str | None,
        due_date: date | None,
        status: TaskStatus,
    ) -> TaskRecord: ...
    def update(self, task: TaskRecord, changes: dict[str, Any]) -> TaskRecord: ...
    def delete(self, task: TaskRecord) -> None: ...


class HealthRepositoryProtocol(Protocol):
    def ping(self) -> None: ...


class PasswordHasher(Protocol):
    def hash(self, password: str) -> str: ...
    def verify(self, password_hash: str, password: str) -> bool: ...


class TokenService(Protocol):
    expires_in_seconds: int

    def create_access_token(self, user_id: int) -> str: ...
    def decode_access_token(self, token: str) -> int: ...
