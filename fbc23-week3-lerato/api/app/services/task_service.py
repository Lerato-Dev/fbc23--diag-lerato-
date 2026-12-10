"""Business rules for tasks.

Every method takes the signed-in user's id and passes it down to the repository,
so a user can only ever reach their own tasks. Another user's task is reported
as "not found" rather than "forbidden", so its existence is not revealed.
"""

from collections import Counter
from datetime import date

from app.domain import DEFAULT_PAGE_LIMIT, TaskStatus
from app.errors import InvalidStatusTransitionError, NotFoundError, PastDueDateError
from app.schemas.task import TaskCreate, TaskUpdate
from app.services.interfaces import (
    TaskCursor,
    TaskPage,
    TaskRecord,
    TaskRepositoryProtocol,
    TaskSummary,
)


def is_overdue(task: TaskRecord, today: date) -> bool:
    """NR-3: the one definition of "overdue", shared by the overdue list and the summary (NR-4).

    Strictly before today, so a task due today still has time. A task with no due
    date can never be late, and a done task is finished, not late.
    """
    return task.due_date is not None and task.due_date < today and task.status != TaskStatus.DONE


class TaskService:
    def __init__(self, tasks: TaskRepositoryProtocol, today: date) -> None:
        # "today" is passed in, never read from the clock here, so a test can fix
        # it to any date and get the same result on every run (ADR-008).
        self.tasks = tasks
        self.today = today

    def list_tasks(
        self,
        user_id: int,
        status: TaskStatus | None = None,
        limit: int = DEFAULT_PAGE_LIMIT,
        after: TaskCursor | None = None,
    ) -> TaskPage:
        # The repository sorts and cuts out the page, because the database does that far
        # faster than Python once there are many tasks. limit and the cursor are already
        # validated by the route (the system boundary), so they are trusted here.
        # One task more than the page is asked for: if it comes back, another page
        # exists. Without it a full last page looks like a middle one, and the client
        # would be sent to an empty page....
        rows = list(self.tasks.list_for_user(user_id, status, limit=limit + 1, after=after))
        # keeps only the limit tasks ,ask extra tast came back,next cursor is null or no extra task
        items = rows[:limit]
        # Counted separately: the page holds at most `limit` tasks, but the client
        # needs the full number to show how many tasks there are.
        total = self.tasks.count_for_user(user_id, status)
        return TaskPage(items=items, total=total, next_cursor=self._next_cursor(rows, limit))

    @staticmethod
    def _next_cursor(rows: list[TaskRecord], limit: int) -> TaskCursor | None:
        if len(rows) <= limit:
            return None
        last_shown = rows[limit - 1]
        
        return TaskCursor(due_date=last_shown.due_date, id=last_shown.id)

    def list_overdue(self, user_id: int) -> list[TaskRecord]:
        overdue = [t for t in self.tasks.list_all_for_user(user_id) if is_overdue(t, self.today)]
        # Most overdue first means the oldest due date first; id breaks ties so the
        # order is the same on every request.
        return sorted(overdue, key=lambda t: (t.due_date, t.id))

    def summary(self, user_id: int) -> TaskSummary:
        tasks = self.tasks.list_all_for_user(user_id)
        # Counted from the same list in one pass, so the numbers cannot disagree:
        # every task has exactly one status, so the three status counts always add
        # up to the total. An empty list gives zeros, not an error (S-9).
        statuses = Counter(t.status for t in tasks)
        return TaskSummary(
            todo=statuses[TaskStatus.TODO],
            in_progress=statuses[TaskStatus.IN_PROGRESS],
            done=statuses[TaskStatus.DONE],
            # The same is_overdue() as the overdue list, so the two always agree.
            overdue=sum(1 for t in tasks if is_overdue(t, self.today)),
            total=len(tasks),
        )

    def get_task(self, user_id: int, task_id: int) -> TaskRecord:
        task = self.tasks.get_for_user(task_id, user_id)
        # Missing and "belongs to someone else" give the same error, so a user cannot
        # discover which task ids exist.
        if task is None:
            raise NotFoundError("Task not found.")
        return task
#NR-2..: a task that is already overdue can still have its title or status updated, so

    def create_task(self, user_id: int, data: TaskCreate) -> TaskRecord:
        self._reject_past_due_date(data.due_date)
        return self.tasks.create(
            user_id=user_id,
            title=data.title,
            description=data.description,
            due_date=data.due_date,
            status=data.status,
        )

    def update_task(self, user_id: int, task_id: int, data: TaskUpdate) -> TaskRecord:
        task = self.get_task(user_id, task_id)
        # exclude_unset keeps only the fields the client sent, so a field left out is
        # not changed. Without it, every missing field would be overwritten with None.
        changes = data.model_dump(exclude_unset=True)
        new_status = changes.get("status")
        if task.status == TaskStatus.DONE and new_status == TaskStatus.TODO:
            raise InvalidStatusTransitionError(
                "A task that is done cannot be moved back to todo."
            )
        # NR-2..: only check the due date if it is actually changing, so a task that is
        # already overdue can still have its title or status updated.
        if "due_date" in changes and changes["due_date"] != task.due_date:
            self._reject_past_due_date(changes["due_date"])
        return self.tasks.update(task, changes)

    def _reject_past_due_date(self, due_date: date | None) -> None:
        # NR-2: the "no past due dates" rule, in two checks:
        #   1. "due_date is not None": a task with no due date is always allowed, so
        #      there is nothing to check. (Comparing None with a date would also crash.)
        #   2. "due_date < self.today": strictly earlier than today. "<", not "<=", so a
        #      task due today is still on time (tested by S-5).
        # self.today comes from the injected clock (ADR-008), so tests can fix the date.
        # Example: today is 9 Dec. Due 8 Dec -> rejected (400). Due 9 Dec -> allowed.
        if due_date is not None and due_date < self.today:
            raise PastDueDateError()

    def delete_task(self, user_id: int, task_id: int) -> None:
        # get_task first, so deleting another user's task fails as "not found".
        task = self.get_task(user_id, task_id)
        self.tasks.delete(task)
