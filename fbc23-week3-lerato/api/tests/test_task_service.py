"""Service-layer tests for tasks (FR-3 to FR-8), using FakeTaskRepository instead of PostgreSQL."""

from datetime import timedelta

import pytest

from app.domain import TaskStatus
from app.errors import InvalidStatusTransitionError, NotFoundError
from app.schemas.task import TaskCreate, TaskUpdate
from app.services.task_service import TaskService
from tests.conftest import TODAY, TOMORROW

# Two users, so every ownership rule can be tested from both sides.
ALICE = 1
BOB = 2


def test_create_task_defaults_status_to_todo(task_service: TaskService) -> None:  # FR-3
    task = task_service.create_task(ALICE, TaskCreate(title="Buy milk"))

    assert task.status == TaskStatus.TODO
    assert task.user_id == ALICE
    assert task.description is None
    assert task.due_date is None


def test_list_returns_only_the_users_own_tasks(task_service: TaskService) -> None:  # FR-4
    task_service.create_task(ALICE, TaskCreate(title="Alice's task"))
    task_service.create_task(BOB, TaskCreate(title="Bob's task"))

    titles = [t.title for t in task_service.list_tasks(ALICE).items]

    assert titles == ["Alice's task"]


def test_list_orders_by_soonest_due_date_with_undated_last(task_service: TaskService) -> None:  # FR-4
    # Created in the "wrong" order on purpose, so the test fails if the list is
    # simply returned in insertion order.
    task_service.create_task(ALICE, TaskCreate(title="No date"))
    # Dates relative to the fixed TODAY: NR-2 rejects past dates, so a hard-coded date would expire.
    task_service.create_task(ALICE, TaskCreate(title="Later", due_date=TODAY + timedelta(days=18)))
    task_service.create_task(ALICE, TaskCreate(title="Sooner", due_date=TOMORROW))

    titles = [t.title for t in task_service.list_tasks(ALICE).items]

    assert titles == ["Sooner", "Later", "No date"]


def test_list_filters_by_status(task_service: TaskService) -> None:  # FR-4
    task_service.create_task(ALICE, TaskCreate(title="Open"))
    task_service.create_task(ALICE, TaskCreate(title="Finished", status=TaskStatus.DONE))

    done = task_service.list_tasks(ALICE, TaskStatus.DONE).items

    assert [t.title for t in done] == ["Finished"]


def test_list_is_empty_when_user_has_no_tasks(task_service: TaskService) -> None:  # FR-4
    assert list(task_service.list_tasks(ALICE).items) == []


def test_get_another_users_task_raises_not_found(task_service: TaskService) -> None:  # FR-5
    bobs_task = task_service.create_task(BOB, TaskCreate(title="Private"))

    with pytest.raises(NotFoundError):
        task_service.get_task(ALICE, bobs_task.id)


def test_get_missing_task_raises_not_found(task_service: TaskService) -> None:  # FR-5
    with pytest.raises(NotFoundError):
        task_service.get_task(ALICE, 999)


def test_partial_update_changes_only_the_fields_sent(task_service: TaskService) -> None:  # FR-6
    task = task_service.create_task(
        ALICE, TaskCreate(title="Original", description="Keep me", due_date=TOMORROW)
    )

    updated = task_service.update_task(ALICE, task.id, TaskUpdate(status=TaskStatus.IN_PROGRESS))

    # Every field that was not sent must be untouched, not reset to None.
    assert updated.status == TaskStatus.IN_PROGRESS
    assert updated.title == "Original"
    assert updated.description == "Keep me"
    assert updated.due_date == TOMORROW


def test_done_task_cannot_move_back_to_todo(task_service: TaskService) -> None:  # FR-8
    task = task_service.create_task(ALICE, TaskCreate(title="Shipped", status=TaskStatus.DONE))

    with pytest.raises(InvalidStatusTransitionError, match="cannot be moved back to todo"):
        task_service.update_task(ALICE, task.id, TaskUpdate(status=TaskStatus.TODO))

    # The rejected change must not have been saved.
    assert task_service.get_task(ALICE, task.id).status == TaskStatus.DONE


def test_done_task_can_move_to_in_progress(task_service: TaskService) -> None:  # FR-8
    # FR-8 only blocks done -> todo; this proves the rule is not stricter than that.
    task = task_service.create_task(ALICE, TaskCreate(title="Reopen", status=TaskStatus.DONE))

    updated = task_service.update_task(ALICE, task.id, TaskUpdate(status=TaskStatus.IN_PROGRESS))

    assert updated.status == TaskStatus.IN_PROGRESS


def test_update_another_users_task_raises_not_found(task_service: TaskService) -> None:  # FR-6
    bobs_task = task_service.create_task(BOB, TaskCreate(title="Bob's"))

    with pytest.raises(NotFoundError):
        task_service.update_task(ALICE, bobs_task.id, TaskUpdate(title="Hijacked"))

    assert task_service.get_task(BOB, bobs_task.id).title == "Bob's"


def test_delete_removes_the_task(task_service: TaskService) -> None:  # FR-7
    task = task_service.create_task(ALICE, TaskCreate(title="Temporary"))

    task_service.delete_task(ALICE, task.id)

    with pytest.raises(NotFoundError):
        task_service.get_task(ALICE, task.id)


def test_delete_another_users_task_raises_not_found(task_service: TaskService) -> None:  # FR-7
    bobs_task = task_service.create_task(BOB, TaskCreate(title="Bob's"))

    with pytest.raises(NotFoundError):
        task_service.delete_task(ALICE, bobs_task.id)

    # Bob's task must still exist: the failed delete removed nothing.
    assert task_service.get_task(BOB, bobs_task.id).title == "Bob's"
