"""NR-2: a due date cannot be in the past. Unit tests with a fixed TODAY (see conftest.py)."""

import pytest

from app.domain import TaskStatus
from app.errors import PastDueDateError
from app.schemas.task import TaskCreate, TaskUpdate
from app.services.task_service import TaskService
from tests.conftest import TODAY, TOMORROW, YESTERDAY
from tests.fakes import FakeTaskRepository

ALICE = 1


def test_create_task_due_yesterday_is_rejected(task_service: TaskService) -> None:  # S-4
    with pytest.raises(PastDueDateError, match="Due date cannot be in the past"):
        task_service.create_task(ALICE, TaskCreate(title="Too late", due_date=YESTERDAY))

    # Nothing was saved: a rejected task must not exist afterwards.
    assert list(task_service.list_tasks(ALICE).items) == []


def test_create_task_due_today_is_accepted(task_service: TaskService) -> None:  # S-5
    # Boundary: today is not "in the past". Catches "<=" written where "<" was meant.
    task = task_service.create_task(ALICE, TaskCreate(title="Due today", due_date=TODAY))

    assert task.due_date == TODAY


def test_title_can_change_on_a_task_already_overdue(
    task_service: TaskService, task_repo: FakeTaskRepository
) -> None:  # S-6
    # Arrange: a task that was created on time and is now overdue. It goes straight
    # into the fake repository, because the service would (rightly) refuse it today.
    old_task = task_repo.create(
        user_id=ALICE, title="Old", description=None, due_date=YESTERDAY, status=TaskStatus.TODO
    )

    updated = task_service.update_task(ALICE, old_task.id, TaskUpdate(title="Renamed"))

    assert updated.title == "Renamed"
    assert updated.due_date == YESTERDAY


def test_update_due_date_to_yesterday_is_rejected(task_service: TaskService) -> None:  # O-4
    task = task_service.create_task(ALICE, TaskCreate(title="Plan", due_date=TOMORROW))

    with pytest.raises(PastDueDateError):
        task_service.update_task(ALICE, task.id, TaskUpdate(due_date=YESTERDAY))

    # The rejected change was not saved.
    assert task_service.get_task(ALICE, task.id).due_date == TOMORROW


def test_resending_an_unchanged_past_due_date_is_allowed(
    task_service: TaskService, task_repo: FakeTaskRepository
) -> None:  # NR-2 "unless the due date is not being changed"
    # A client that sends the whole task back (title + the same old due date) is not
    # changing the due date, so it must not be rejected.
    old_task = task_repo.create(
        user_id=ALICE, title="Old", description=None, due_date=YESTERDAY, status=TaskStatus.TODO
    )

    updated = task_service.update_task(
        ALICE, old_task.id, TaskUpdate(title="Renamed", due_date=YESTERDAY)
    )

    assert updated.title == "Renamed"
