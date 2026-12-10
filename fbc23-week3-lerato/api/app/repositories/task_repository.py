"""Data access for tasks. Together with the other repositories, this is the only
place in the application that talks to the database (Week 2's taskModel.ts).

Every query filters by user_id, which is what keeps one user out of another's tasks.
"""

from collections.abc import Sequence
from datetime import date
from typing import Any

from sqlalchemy import ColumnElement, and_, func, or_, select
from sqlalchemy.orm import Session

from app.db.models import Task
from app.domain import TaskStatus
from app.services.interfaces import TaskCursor


def _filters(user_id: int, status: TaskStatus | None) -> list[ColumnElement[bool]]:
    # One place for the WHERE clause, so the page and the total can never
    # disagree about which tasks match.
    conditions = [Task.user_id == user_id]
    if status is not None:
        conditions.append(Task.status == status)
    return conditions


def _comes_after(cursor: TaskCursor) -> ColumnElement[bool]:
    # NR-1 (ADR-009): "sorts after the cursor task" in ORDER BY due_date NULLS LAST, id.
    # Two cases, because any comparison with NULL (due_date > NULL) is never true.
    if cursor.due_date is None:
        # The cursor is already among the undated tasks at the end: only those with
        # a bigger id are left.
        return and_(Task.due_date.is_(None), Task.id > cursor.id)
    # Due later; or due the same day with a bigger id; or undated, as those come last.
    return or_(
        Task.due_date > cursor.due_date,
        and_(Task.due_date == cursor.due_date, Task.id > cursor.id),
        Task.due_date.is_(None),
    )


class TaskRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def list_for_user(
        self, user_id: int, status: TaskStatus | None, *, limit: int, after: TaskCursor | None
    ) -> Sequence[Task]:
        # SELECT * FROM tasks WHERE user_id = :user_id [AND status = :status]
        #   [AND <comes after the cursor>]
        # ORDER BY due_date ASC NULLS LAST, id ASC LIMIT :limit
        # id is the tie-breaker: it gives every task one fixed position, which is what
        # lets a cursor say exactly where the last page stopped.
        conditions = _filters(user_id, status)
        if after is not None:
            conditions.append(_comes_after(after))
        stmt = (
            select(Task)
            .where(*conditions)
            .order_by(Task.due_date.asc().nulls_last(), Task.id.asc())
            .limit(limit)
        )
        return list(self.session.scalars(stmt))

    def count_for_user(self, user_id: int, status: TaskStatus | None) -> int:
        # SELECT count(*) FROM tasks WHERE ... (same filters as list_for_user, no paging)
        stmt = select(func.count()).select_from(Task).where(*_filters(user_id, status))
        return self.session.scalar(stmt) or 0

    def list_all_for_user(self, user_id: int) -> Sequence[Task]:
        # NR-3/NR-4: every task the user has, unpaged. The service applies the
        # "overdue" rule itself, so the unit tests test the real rule and not a copy
        # of it in the fake repository.
        stmt = select(Task).where(Task.user_id == user_id)
        return list(self.session.scalars(stmt))

    def get_for_user(self, task_id: int, user_id: int) -> Task | None:
        stmt = select(Task).where(Task.id == task_id, Task.user_id == user_id)
        return self.session.scalars(stmt).first()

    def create(
        self,
        *,
        user_id: int,
        title: str,
        description: str | None,
        due_date: date | None,
        status: TaskStatus,
    ) -> Task:
        task = Task(
            user_id=user_id,
            title=title,
            description=description,
            due_date=due_date,
            status=status,
        )
        self.session.add(task)
        self.session.commit()
        self.session.refresh(task)  # load id, created_at, updated_at set by the database
        return task

    def update(self, task: Task, changes: dict[str, Any]) -> Task:
        for field, value in changes.items():
            setattr(task, field, value)
        self.session.commit()
        self.session.refresh(task)
        return task

    def delete(self, task: Task) -> None:
        self.session.delete(task)
        self.session.commit()
