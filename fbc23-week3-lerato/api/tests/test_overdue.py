"""NR-3: overdue tasks. Unit tests with the fake repository and the fixed TODAY."""

from datetime import date, timedelta

from app.domain import TaskStatus
from app.services.task_service import TaskService
from tests.conftest import TODAY, TOMORROW, YESTERDAY
from tests.fakes import FakeTaskRepository

ALICE = 1
BOB = 2


def add(
    repo: FakeTaskRepository,
    user_id: int,
    title: str,
    due_date: date | None,
    status: TaskStatus = TaskStatus.TODO,
) -> None:
    # Straight into the fake repository, not through the service: the service
    # (rightly, NR-2) refuses past due dates, but an overdue task is exactly a task
    # that was created on time and whose due date has since passed.
    repo.create(user_id=user_id, title=title, description=None, due_date=due_date, status=status)


def overdue_titles(service: TaskService, user_id: int) -> list[str]:
    return [t.title for t in service.list_overdue(user_id)]


def test_only_unfinished_tasks_with_a_past_due_date_are_overdue(
    task_service: TaskService, task_repo: FakeTaskRepository
) -> None:  # S-7
    # Arrange: one task for each way of NOT being overdue, plus the one that is.
    add(task_repo, ALICE, "Done yesterday", YESTERDAY, TaskStatus.DONE)
    add(task_repo, ALICE, "Todo yesterday", YESTERDAY, TaskStatus.TODO)
    add(task_repo, ALICE, "Due tomorrow", TOMORROW)
    add(task_repo, ALICE, "No due date", None)

    # Act and Assert
    assert overdue_titles(task_service, ALICE) == ["Todo yesterday"]


def test_each_user_sees_only_their_own_overdue_tasks(
    task_service: TaskService, task_repo: FakeTaskRepository
) -> None:  # S-8
    # Arrange: both users have a late task, so a missing user filter would show both.
    add(task_repo, ALICE, "Alice late", YESTERDAY)
    add(task_repo, BOB, "Bob late", YESTERDAY)

    # Act and Assert
    assert overdue_titles(task_service, ALICE) == ["Alice late"]
    assert overdue_titles(task_service, BOB) == ["Bob late"]


def test_a_task_due_today_is_not_overdue(
    task_service: TaskService, task_repo: FakeTaskRepository
) -> None:  # O-3
    # Arrange: boundary, due today means there is still time.
    add(task_repo, ALICE, "Due today", TODAY)

    # Act and Assert: catches "<=" written where "<" was meant.
    assert overdue_titles(task_service, ALICE) == []


def test_most_overdue_comes_first(
    task_service: TaskService, task_repo: FakeTaskRepository
) -> None:  # NR-3 order
    # Arrange: added in a mixed order, so the test fails if the list is not sorted.
    add(task_repo, ALICE, "5 days late", TODAY - timedelta(days=5))
    add(task_repo, ALICE, "1 day late", YESTERDAY, TaskStatus.IN_PROGRESS)
    add(task_repo, ALICE, "10 days late", TODAY - timedelta(days=10))

    # Act and Assert: in_progress counts too, because only "done" is excluded.
    assert overdue_titles(task_service, ALICE) == ["10 days late", "5 days late", "1 day late"]
