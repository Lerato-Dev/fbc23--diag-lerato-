"""In-memory stand-ins for the database and the password hasher.

They have the same methods as the real repositories (see app/services/interfaces.py),
so the services cannot tell the difference. No PostgreSQL, no Docker, no network:
the service tests run in milliseconds and test only the business rules.
"""

from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from typing import Any

from app.domain import TaskStatus
from app.services.interfaces import TaskCursor


def _now() -> datetime:
    return datetime.now(UTC)


def _sort_key(task: "FakeTask | TaskCursor") -> tuple[bool, date, int]:
    # Same order as the SQL: due date ascending, no due date last, then id.
    return (task.due_date is None, task.due_date or date.min, task.id)


@dataclass
class FakeUser:
    id: int
    email: str
    password_hash: str
    created_at: datetime = field(default_factory=_now)


@dataclass
class FakeTask:
    id: int
    user_id: int
    title: str
    description: str | None
    due_date: date | None
    status: TaskStatus
    created_at: datetime = field(default_factory=_now)
    updated_at: datetime = field(default_factory=_now)


class FakeUserRepository:
    def __init__(self) -> None:
        self.users: dict[int, FakeUser] = {}
        self._next_id = 1

    def get_by_id(self, user_id: int) -> FakeUser | None:
        return self.users.get(user_id)

    def get_by_email(self, email: str) -> FakeUser | None:
        return next((u for u in self.users.values() if u.email == email), None)

    def create(self, *, email: str, password_hash: str) -> FakeUser:
        user = FakeUser(id=self._next_id, email=email, password_hash=password_hash)
        self.users[user.id] = user
        self._next_id += 1
        return user


class FakeTaskRepository:
    def __init__(self) -> None:
        self.tasks: dict[int, FakeTask] = {}
        self._next_id = 1

    def _matching(self, user_id: int, status: TaskStatus | None) -> list[FakeTask]:
        return [
            t for t in self.tasks.values()
            if t.user_id == user_id and (status is None or t.status == status)
        ]

    def list_for_user(
        self, user_id: int, status: TaskStatus | None, *, limit: int, after: TaskCursor | None
    ) -> list[FakeTask]:
        ordered = sorted(self._matching(user_id, status), key=_sort_key)
        if after is not None:
            # Python compares tuples item by item, which is exactly "sorts after the
            # cursor". The real SQL needs more care with NULL; the API tests cover it.
            start = _sort_key(after)
            ordered = [t for t in ordered if _sort_key(t) > start]
        return ordered[:limit]

    def count_for_user(self, user_id: int, status: TaskStatus | None) -> int:
        return len(self._matching(user_id, status))

    def list_all_for_user(self, user_id: int) -> list[FakeTask]:
        return self._matching(user_id, None)

    def get_for_user(self, task_id: int, user_id: int) -> FakeTask | None:
        task = self.tasks.get(task_id)
        return task if task is not None and task.user_id == user_id else None

    def create(
        self,
        *,
        user_id: int,
        title: str,
        description: str | None,
        due_date: date | None,
        status: TaskStatus,
    ) -> FakeTask:
        task = FakeTask(
            id=self._next_id,
            user_id=user_id,
            title=title,
            description=description,
            due_date=due_date,
            status=status,
        )
        self.tasks[task.id] = task
        self._next_id += 1
        return task

    def update(self, task: FakeTask, changes: dict[str, Any]) -> FakeTask:
        for name, value in changes.items():
            setattr(task, name, value)
        task.updated_at = _now()
        return task

    def delete(self, task: FakeTask) -> None:
        del self.tasks[task.id]


class FakePasswordHasher:
    """Readable, deterministic 'hash' so the tests can check what was stored."""

    def hash(self, password: str) -> str:
        return f"hashed::{password}"

    def verify(self, password_hash: str, password: str) -> bool:
        return password_hash == f"hashed::{password}"
