"""Business rules for tasks.

Every method takes the signed-in user's id and passes it down to the repository,
so a user can only ever reach their own tasks. Another user's task is reported
as "not found" rather than "forbidden", so its existence is not revealed.
"""

from collections.abc import Sequence

from app.domain import TaskStatus
from app.errors import InvalidStatusTransitionError, NotFoundError
from app.schemas.task import TaskCreate, TaskUpdate
from app.services.interfaces import TaskRecord, TaskRepositoryProtocol


class TaskService:
     # Connect the service to the task repository.
    def __init__(self, tasks: TaskRepositoryProtocol) -> None:
        self.tasks = tasks

    def list_tasks(self, user_id: int, status: TaskStatus | None = None) -> Sequence[TaskRecord]:
        # Get the user's tasks, optionally filtered by status.
        # Tasks are sorted by due date, with tasks without a due date last.
       
        return self.tasks.list_for_user(user_id, status)

    def get_task(self, user_id: int, task_id: int) -> TaskRecord:
         # Find a task that belongs to the signed-in user.
        task = self.tasks.get_for_user(task_id, user_id)
        # Do not reveal whether a task belongs to another user.
        if task is None:
            raise NotFoundError("Task not found.")
        return task

    def create_task(self, user_id: int, data: TaskCreate) -> TaskRecord:
        # Create a new task using the validated information.
        # The task is saved under the signed-in user's account.
        return self.tasks.create(
            user_id=user_id,
            title=data.title,
            description=data.description,
            due_date=data.due_date,
            status=data.status,
        )

    def update_task(self, user_id: int, task_id: int, data: TaskUpdate) -> TaskRecord:
        # Check that the task exists and belongs to the user.
        task = self.get_task(user_id, task_id)
        # exclude_unset: only the fields the client actually sent.
        # Include only the fields the user provided.
        # Any fields not sent will remain unchanged.
        changes = data.model_dump(exclude_unset=True)
          # A completed task cannot be moved back to todo.
        new_status = changes.get("status")
        if task.status == TaskStatus.DONE and new_status == TaskStatus.TODO:
            raise InvalidStatusTransitionError(
                "A task that is done cannot be moved back to todo."
            )
          # Save the changes if the update is allowed.
        return self.tasks.update(task, changes)

    def delete_task(self, user_id: int, task_id: int) -> None:
          # Check that the task belongs to the signed-in user.
        task = self.get_task(user_id, task_id)
         # Delete the task after the ownership check.
        self.tasks.delete(task)
