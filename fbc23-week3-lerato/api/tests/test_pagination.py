"""NR-1: cursor pagination on the task list (ADR-009). Unit tests with the fake repository.

The 400 cases (limit=0, limit=51, a broken cursor) are checked at the HTTP boundary,
so they live in the API tests, not here. The real SQL "after the cursor" condition
is also only tested there: the fake compares Python tuples, which is simpler.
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


def add_undated_tasks(service: TaskService, user_id: int, count: int) -> None:
    # No due date, so these sort after every dated task, in the order they were created.
    for n in range(1, count + 1):
        service.create_task(user_id, TaskCreate(title=f"Undated {n}"))


def all_titles(service: TaskService, user_id: int, limit: int) -> list[list[str]]:
    # Follows next_cursor from the first page to the last, like a real client.
    pages = []
    page = service.list_tasks(user_id, limit=limit)
    pages.append([t.title for t in page.items])
    while page.next_cursor is not None:
        page = service.list_tasks(user_id, limit=limit, after=page.next_cursor)
        pages.append([t.title for t in page.items])
    return pages


def test_next_cursor_gives_page_two_with_tasks_four_to_six(task_service: TaskService) -> None:  # S-1
    # Arrange
    add_tasks(task_service, ALICE, 7)
    # Bob's tasks must not appear in Alice's pages or be counted in her total.
    add_tasks(task_service, BOB, 2)
    first = task_service.list_tasks(ALICE, limit=3)

    # Act: the cursor from page 1 asks for the tasks after Task 3.
    second = task_service.list_tasks(ALICE, limit=3, after=first.next_cursor)

    # Assert: the total is all 7 of Alice's tasks, not only the 3 on this page.
    assert [t.title for t in first.items] == ["Task 1", "Task 2", "Task 3"]
    assert [t.title for t in second.items] == ["Task 4", "Task 5", "Task 6"]
    assert second.total == 7


def test_following_every_cursor_returns_each_task_once_and_ends(task_service: TaskService) -> None:  # S-2
    # Arrange
    add_tasks(task_service, ALICE, 7)

    # Act
    pages = all_titles(task_service, ALICE, limit=3)

    # Assert: the last page is short and has no cursor, so the client knows to stop.
    assert pages == [["Task 1", "Task 2", "Task 3"], ["Task 4", "Task 5", "Task 6"], ["Task 7"]]


def test_a_full_last_page_has_no_next_cursor(task_service: TaskService) -> None:  # O-9
    # Arrange: exactly two full pages. Without the "fetch one extra" check the service
    # cannot tell this last page from a middle one, and would send the client to an
    # empty third page.
    add_tasks(task_service, ALICE, 6)

    # Act
    pages = all_titles(task_service, ALICE, limit=3)

    # Assert
    assert pages == [["Task 1", "Task 2", "Task 3"], ["Task 4", "Task 5", "Task 6"]]


def test_a_task_added_between_pages_does_not_repeat_a_task(task_service: TaskService) -> None:  # O-10
    # Arrange: the reason for cursors. With offset, a new task at the top pushes Task 3
    # from page 1 onto page 2, so the client would see it twice.
    add_tasks(task_service, ALICE, 7)
    first = task_service.list_tasks(ALICE, limit=3)
    task_service.create_task(ALICE, TaskCreate(title="Due today", due_date=TODAY))

    # Act
    second = task_service.list_tasks(ALICE, limit=3, after=first.next_cursor)

    # Assert: page 2 starts right after Task 3, whatever was added before it.
    assert [t.title for t in second.items] == ["Task 4", "Task 5", "Task 6"]


def test_pages_cross_from_dated_to_undated_tasks(task_service: TaskService) -> None:  # O-11
    # Arrange: page 2 starts with dated tasks and ends in the undated ones, and page 3
    # starts from a cursor whose due date is empty.
    add_tasks(task_service, ALICE, 3)
    add_undated_tasks(task_service, ALICE, 3)

    # Act
    pages = all_titles(task_service, ALICE, limit=2)

    # Assert
    assert pages == [
        ["Task 1", "Task 2"],
        ["Task 3", "Undated 1"],
        ["Undated 2", "Undated 3"],
    ]


def test_total_counts_only_tasks_matching_the_status_filter(task_service: TaskService) -> None:  # O-2
    # Arrange: two statuses, so a total that ignores the filter would give 7.
    add_tasks(task_service, ALICE, 4, status=TaskStatus.DONE)
    add_tasks(task_service, ALICE, 3, status=TaskStatus.TODO)

    # Act
    page = task_service.list_tasks(ALICE, TaskStatus.DONE, limit=2)

    # Assert
    assert len(page.items) == 2
    assert all(t.status == TaskStatus.DONE for t in page.items)
    # 4 done tasks, not 7: the total must use the same filter as the page.
    assert page.total == 4


def test_without_limit_the_default_page_size_is_used(task_service: TaskService) -> None:  # NR-1 default
    # Arrange: 2 more tasks than one page, so the page must stop at the default.
    add_tasks(task_service, ALICE, DEFAULT_PAGE_LIMIT + 2)

    # Act: no limit given.
    page = task_service.list_tasks(ALICE)

    # Assert
    assert len(page.items) == DEFAULT_PAGE_LIMIT
    assert page.total == DEFAULT_PAGE_LIMIT + 2
    assert page.next_cursor is not None


def test_a_user_with_no_tasks_gets_an_empty_page_and_no_cursor(task_service: TaskService) -> None:
    # Arrange: nothing. The service must not try to build a cursor from a missing last task.

    # Act
    page = task_service.list_tasks(ALICE)

    # Assert
    assert list(page.items) == []
    assert page.total == 0
    assert page.next_cursor is None
