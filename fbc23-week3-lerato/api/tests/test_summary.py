"""NR-4: task summary. Unit tests with the fake repository and the fixed TODAY."""

from datetime import date

from app.domain import TaskStatus
from app.services.interfaces import TaskSummary
from app.services.task_service import TaskService
from tests.conftest import TOMORROW, YESTERDAY
from tests.fakes import FakeTaskRepository

ALICE = 1
BOB = 2


def add(
    repo: FakeTaskRepository, user_id: int, status: TaskStatus, due_date: date | None = None
) -> None:
    # Straight into the fake repository, so overdue tasks can be set up (see test_overdue.py).
    repo.create(user_id=user_id, title="t", description=None, due_date=due_date, status=status)


def test_user_with_no_tasks_gets_all_zeros(task_service: TaskService) -> None:  # S-9
    # Arrange: no tasks on purpose.

    # Act and Assert: zeros, not an error, because an empty account is a normal
    # state, not a missing resource.
    assert task_service.summary(ALICE) == TaskSummary(
        todo=0, in_progress=0, done=0, overdue=0, total=0
    )


def test_counts_are_correct_and_the_statuses_add_up_to_the_total(
    task_service: TaskService, task_repo: FakeTaskRepository
) -> None:  # S-10
    # Arrange
    add(task_repo, ALICE, TaskStatus.TODO)
    add(task_repo, ALICE, TaskStatus.TODO, YESTERDAY)           # todo AND overdue
    add(task_repo, ALICE, TaskStatus.IN_PROGRESS, TOMORROW)
    add(task_repo, ALICE, TaskStatus.DONE)
    add(task_repo, ALICE, TaskStatus.DONE, YESTERDAY)           # done: late date, but not overdue
    add(task_repo, ALICE, TaskStatus.DONE)

    # Act
    summary = task_service.summary(ALICE)

    # Assert: different numbers for each status, so a mixed-up count cannot pass by luck.
    assert summary == TaskSummary(todo=2, in_progress=1, done=3, overdue=1, total=6)
    assert summary.todo + summary.in_progress + summary.done == summary.total


def test_summary_counts_only_the_signed_in_users_tasks(
    task_service: TaskService, task_repo: FakeTaskRepository
) -> None:  # O-5
    # Arrange: Bob has tasks Alice must not see, including an overdue one.
    add(task_repo, ALICE, TaskStatus.TODO)
    add(task_repo, BOB, TaskStatus.TODO, YESTERDAY)
    add(task_repo, BOB, TaskStatus.DONE)

    # Act and Assert
    assert task_service.summary(ALICE) == TaskSummary(
        todo=1, in_progress=0, done=0, overdue=0, total=1
    )


def test_overdue_count_agrees_with_the_overdue_list(
    task_service: TaskService, task_repo: FakeTaskRepository
) -> None:  # NR-3 and NR-4 must use the same definition of "overdue"
    # Arrange: 2 overdue, 1 done but late, 1 not late yet.
    add(task_repo, ALICE, TaskStatus.TODO, YESTERDAY)
    add(task_repo, ALICE, TaskStatus.IN_PROGRESS, YESTERDAY)
    add(task_repo, ALICE, TaskStatus.DONE, YESTERDAY)
    add(task_repo, ALICE, TaskStatus.TODO, TOMORROW)

    # Act and Assert: if the two endpoints used different rules, these numbers would differ.
    assert task_service.summary(ALICE).overdue == len(task_service.list_overdue(ALICE)) == 2
