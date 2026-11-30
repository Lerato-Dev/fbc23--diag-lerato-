"""Data access for tasks. Together with the other repositories, this is the only
place in the application that talks to the database (Week 2's taskModel.ts).

Every query filters by user_id, which is what keeps one user out of another's tasks.
"""

from collections.abc import Sequence
from datetime import date
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Task
from app.domain import TaskStatus


class TaskRepository:
    # Initialise the repository with a database session.
    # The session is used to read, create, update, and delete tasks.
    def __init__(self, session: Session) -> None:
        self.session = session
      # Get all tasks belonging to a user.
      # Optionally filter the tasks by status and sort them by due date.
    def list_for_user(self, user_id: int, status: TaskStatus | None = None) -> Sequence[Task]:
        # SELECT * FROM tasks WHERE user_id = :user_id [AND status = :status]
        # ORDER BY due_date ASC NULLS LAST, id ASC
        stmt = select(Task).where(Task.user_id == user_id)
        if status is not None:
            stmt = stmt.where(Task.status == status)
        stmt = stmt.order_by(Task.due_date.asc().nulls_last(), Task.id.asc())
        return list(self.session.scalars(stmt))
    # Find a specific task that belongs to a particular user.
    # Return the task if it exists, otherwise return None.
    def get_for_user(self, task_id: int, user_id: int) -> Task | None:
        stmt = select(Task).where(Task.id == task_id, Task.user_id == user_id)
        return self.session.scalars(stmt).first()
 # Create a new task, save it to the database,
 # and return the saved task with its generated values.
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
 # Update the fields of an existing task using the changes provided.
 # Save the changes and return the updated task.
    def update(self, task: Task, changes: dict[str, Any]) -> Task:
        for field, value in changes.items():
            setattr(task, field, value)
        self.session.commit()
        self.session.refresh(task)
        return task
 # Delete an existing task from the database.
    def delete(self, task: Task) -> None:
        self.session.delete(task)
        self.session.commit()
