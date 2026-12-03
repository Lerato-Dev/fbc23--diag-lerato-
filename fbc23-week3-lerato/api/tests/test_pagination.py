"""NR-1: pagination on the task list. Unit tests with the fake repository.

The 400 cases (limit=0, limit=51, offset=-1) are checked at the HTTP boundary,
so they live in the API tests, not here.
"""

from datetime import timedelta

from app.domain import DEFAULT_PAGE_LIMIT, TaskStatus
from app.schemas.task import TaskCreate
from app.services.task_service import TaskService
from tests.conftest import TODAY

ALICE = 1
BOB = 2


def add_tasks(
    service: TaskService, user_id: int, count: int, status: TaskStatus = TaskStatus.TODO
) -> None:
    # "Task 1" is due tomorrow, "Task 2" the day after, and so on, so the expected
    # order is easy to read. Created in reverse to prove the list is sorted, not
    # simply returned in the order it was saved.
    for n in range(count, 0, -1):
        service.create_task(
            user_id,
            TaskCreate(title=f"Task {n}", due_date=TODAY + timedelta(days=n), status=status),
        )


def test_page_two_with_limit_three_returns_tasks_four_to_six(task_service: TaskService) -> None:  # S-1
    add_tasks(task_service, ALICE, 7)
    # Bob's tasks must not appear in Alice's page or be counted in her total.
    add_tasks(task_service, BOB, 2)

    page = task_service.list_tasks(ALICE, limit=3, offset=3)

    assert [t.title for t in page.items] == ["Task 4", "Task 5", "Task 6"]
    assert page.total == 7


def test_offset_past_the_end_returns_empty_page_with_correct_total(task_service: TaskService) -> None:  # S-2
    add_tasks(task_service, ALICE, 7)

    page = task_service.list_tasks(ALICE, limit=3, offset=10)

    assert list(page.items) == []
    assert page.total == 7


def test_total_counts_only_tasks_matching_the_status_filter(task_service: TaskService) -> None:  # O-2
    add_tasks(task_service, ALICE, 4, status=TaskStatus.DONE)
    add_tasks(task_service, ALICE, 3, status=TaskStatus.TODO)

    page = task_service.list_tasks(ALICE, TaskStatus.DONE, limit=2, offset=0)

    assert len(page.items) == 2
    assert all(t.status == TaskStatus.DONE for t in page.items)
    # 4 done tasks, not 7: the total must use the same filter as the page.
    assert page.total == 4


def test_without_limit_the_default_page_size_is_used(task_service: TaskService) -> None:  # NR-1 default
    add_tasks(task_service, ALICE, DEFAULT_PAGE_LIMIT + 2)

    page = task_service.list_tasks(ALICE)

    assert len(page.items) == DEFAULT_PAGE_LIMIT
    assert page.total == DEFAULT_PAGE_LIMIT + 2
