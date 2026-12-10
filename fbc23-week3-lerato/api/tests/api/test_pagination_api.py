"""NR-1 through real HTTP and PostgreSQL: the 400s (S-3), the boundaries, and the real
"after the cursor" SQL (ADR-009)."""

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from tests.conftest import TODAY

TASKS = "/api/tasks"


def add_tasks(client: TestClient, headers: dict[str, str], count: int, status: str = "todo") -> None:
    # "Task 1" is due tomorrow, "Task 2" the day after...; created in reverse order so
    # the test fails if the database does not sort.
    for n in range(count, 0, -1):
        due = (TODAY + timedelta(days=n)).isoformat()
        response = client.post(
            TASKS, json={"title": f"Task {n}", "due_date": due, "status": status}, headers=headers
        )
        assert response.status_code == 201


def add_undated_tasks(client: TestClient, headers: dict[str, str], count: int) -> None:
    for n in range(1, count + 1):
        response = client.post(TASKS, json={"title": f"Undated {n}"}, headers=headers)
        assert response.status_code == 201


def all_titles(client: TestClient, headers: dict[str, str], limit: int) -> list[list[str]]:
    # Follows next_cursor from the first page to the last, like a real client.
    pages = []
    body = client.get(f"{TASKS}?limit={limit}", headers=headers).json()
    pages.append([t["title"] for t in body["items"]])
    while body["next_cursor"] is not None:
        body = client.get(f"{TASKS}?limit={limit}&cursor={body['next_cursor']}", headers=headers).json()
        pages.append([t["title"] for t in body["items"]])
    return pages


def test_page_two_comes_from_the_real_sql(client: TestClient, alice: dict[str, str]) -> None:  # S-1
    # Arrange: the unit test checks the fake; only this test runs the real
    # ORDER BY ... WHERE (after the cursor) ... LIMIT against PostgreSQL.
    add_tasks(client, alice, 7)
    first = client.get(f"{TASKS}?limit=3", headers=alice).json()

    # Act
    body = client.get(f"{TASKS}?limit=3&cursor={first['next_cursor']}", headers=alice).json()

    # Assert
    assert [t["title"] for t in body["items"]] == ["Task 4", "Task 5", "Task 6"]
    assert (body["total"], body["limit"]) == (7, 3)
    assert body["next_cursor"] is not None


def test_following_every_cursor_returns_each_task_once(client: TestClient, alice: dict[str, str]) -> None:  # S-2
    # Arrange
    add_tasks(client, alice, 7)

    # Act
    pages = all_titles(client, alice, limit=3)

    # Assert: the last page carries next_cursor null, which ended the loop.
    assert pages == [["Task 1", "Task 2", "Task 3"], ["Task 4", "Task 5", "Task 6"], ["Task 7"]]


def test_pages_cross_from_dated_to_undated_tasks_in_the_real_sql(
    client: TestClient, alice: dict[str, str]
) -> None:  # O-11
    # Arrange: the SQL needs a separate condition for a cursor with no due date,
    # because "due_date > NULL" is never true. This walks across that boundary.
    add_tasks(client, alice, 3)
    add_undated_tasks(client, alice, 3)

    # Act
    pages = all_titles(client, alice, limit=2)

    # Assert
    assert pages == [
        ["Task 1", "Task 2"],
        ["Task 3", "Undated 1"],
        ["Undated 2", "Undated 3"],
    ]


def test_a_task_added_between_pages_does_not_repeat_a_task(
    client: TestClient, alice: dict[str, str]
) -> None:  # O-10
    # Arrange: with offset, this new task would push Task 3 onto page 2 as well.
    add_tasks(client, alice, 7)
    first = client.get(f"{TASKS}?limit=3", headers=alice).json()
    client.post(TASKS, json={"title": "Due today", "due_date": TODAY.isoformat()}, headers=alice)

    # Act
    body = client.get(f"{TASKS}?limit=3&cursor={first['next_cursor']}", headers=alice).json()

    # Assert
    assert [t["title"] for t in body["items"]] == ["Task 4", "Task 5", "Task 6"]


@pytest.mark.parametrize(
    "query",
    ["limit=0", "limit=51", "cursor=not-a-cursor", "cursor=eyJ4IjogMX0"],
)
def test_out_of_range_limit_or_broken_cursor_returns_400(
    client: TestClient, alice: dict[str, str], query: str
) -> None:  # S-3
    # Arrange: a limit one step outside 1-50, or a cursor the server never issued.

    # Act
    response = client.get(f"{TASKS}?{query}", headers=alice)

    # Assert: a clear message, so the field that was wrong is named.
    assert response.status_code == 400
    field = query.split("=")[0]
    assert field in response.json()["errors"]


@pytest.mark.parametrize("limit", [1, 50])
def test_limits_exactly_on_the_boundary_are_accepted(
    client: TestClient, alice: dict[str, str], limit: int
) -> None:  # O-1
    # Arrange: the exact edges, to catch "<" written where "<=" was meant.

    # Act and Assert
    assert client.get(f"{TASKS}?limit={limit}", headers=alice).status_code == 200


def test_a_limit_that_is_not_a_number_returns_400(client: TestClient, alice: dict[str, str]) -> None:  # O-6
    # Arrange: nothing to set up; a real client can send any text in the URL.

    # Act
    response = client.get(f"{TASKS}?limit=abc", headers=alice)

    # Assert: 400 from our error format, not a 500 crash.
    assert response.status_code == 400
    assert "limit" in response.json()["errors"]


def test_status_filter_and_pagination_together(client: TestClient, alice: dict[str, str]) -> None:  # O-2
    # Arrange: two statuses, so a total that ignores the filter would give 7.
    add_tasks(client, alice, 4, status="done")
    add_tasks(client, alice, 3, status="todo")

    # Act
    body = client.get(f"{TASKS}?status=done&limit=2", headers=alice).json()

    # Assert: the page and the total use the same filter.
    assert len(body["items"]) == 2
    assert {t["status"] for t in body["items"]} == {"done"}
    assert body["total"] == 4


# O-12: a due date changes after the cursor was sent (ADR-009). The cursor holds the
# due date and id the last task had WHEN THE PAGE WAS SENT, not a link to the task.
# So page 2 still starts at that old position, and only the task that moved can be
# shown twice or missed; no other task is repeated or skipped.


def ids_by_title(client: TestClient, headers: dict[str, str]) -> dict[str, int]:
    return {t["title"]: t["id"] for t in client.get(f"{TASKS}?limit=50", headers=headers).json()["items"]}


def titles_after(client: TestClient, headers: dict[str, str], cursor: str) -> list[str]:
    # Every task after the cursor, following next_cursor to the end.
    titles: list[str] = []
    next_cursor: str | None = cursor
    while next_cursor is not None:
        body = client.get(f"{TASKS}?limit=3&cursor={next_cursor}", headers=headers).json()
        titles += [t["title"] for t in body["items"]]
        next_cursor = body["next_cursor"]
    return titles


def test_cursor_still_works_when_its_task_is_deleted(
    client: TestClient, alice: dict[str, str]
) -> None:  # O-12
    # Arrange: page 1 ends on Task 3, then Task 3 is deleted (on another device, say).
    add_tasks(client, alice, 7)
    first = client.get(f"{TASKS}?limit=3", headers=alice).json()
    client.delete(f"{TASKS}/{ids_by_title(client, alice)['Task 3']}", headers=alice)

    # Act
    response = client.get(f"{TASKS}?limit=3&cursor={first['next_cursor']}", headers=alice)

    # Assert: 200, not 404. The cursor is a position, so it needs no task to look up.
    assert response.status_code == 200
    assert [t["title"] for t in response.json()["items"]] == ["Task 4", "Task 5", "Task 6"]


def test_cursor_task_moved_later_is_shown_again_and_nothing_else_repeats(
    client: TestClient, alice: dict[str, str]
) -> None:  # O-12
    # Arrange: page 1 is Tasks 1-3, then Task 3 (the cursor task) is moved after Task 7.
    add_tasks(client, alice, 7)
    first = client.get(f"{TASKS}?limit=3", headers=alice).json()
    later = (TODAY + timedelta(days=10)).isoformat()
    client.patch(f"{TASKS}/{ids_by_title(client, alice)['Task 3']}", json={"due_date": later}, headers=alice)

    # Act
    rest = titles_after(client, alice, first["next_cursor"])

    # Assert: page 2 still starts at Task 4. Task 3 shows again at its new, later
    # place, which is where it now belongs; Tasks 4-7 each appear once.
    assert rest == ["Task 4", "Task 5", "Task 6", "Task 7", "Task 3"]


def test_unseen_task_moved_before_the_cursor_is_the_only_one_missed(
    client: TestClient, alice: dict[str, str]
) -> None:  # O-12
    # Arrange: page 1 is Tasks 1-3, then Task 5 (not seen yet) is moved to today,
    # which sorts before Task 1, so it is now behind the cursor.
    add_tasks(client, alice, 7)
    first = client.get(f"{TASKS}?limit=3", headers=alice).json()
    client.patch(
        f"{TASKS}/{ids_by_title(client, alice)['Task 5']}",
        json={"due_date": TODAY.isoformat()},
        headers=alice,
    )

    # Act
    rest = titles_after(client, alice, first["next_cursor"])

    # Assert: only Task 5 is missed in this scroll; every other task still appears.
    # It is not lost: it is first on page 1 the next time the list is loaded.
    assert rest == ["Task 4", "Task 6", "Task 7"]
    assert client.get(f"{TASKS}?limit=3", headers=alice).json()["items"][0]["title"] == "Task 5"
