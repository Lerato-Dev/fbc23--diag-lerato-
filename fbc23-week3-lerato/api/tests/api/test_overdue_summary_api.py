"""NR-3 and NR-4 through real HTTP and PostgreSQL, plus the checks every endpoint shares.

Overdue tasks cannot be created through the API (NR-2 rejects past dates), so these
tests create tasks on time and then move the clock forward, which is how a task
really becomes overdue.
"""

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from tests.api.conftest import Clock
from tests.conftest import TOMORROW

TASKS = "/api/tasks"


def create(client: TestClient, headers: dict[str, str], title: str, **fields: str) -> None:
    response = client.post(TASKS, json={"title": title, **fields}, headers=headers)
    assert response.status_code == 201, response.text


def test_only_the_unfinished_late_task_is_overdue(
    client: TestClient, alice: dict[str, str], clock: Clock
) -> None:  # S-7
    # Arrange: one task for each way of NOT being overdue, plus the one that is.
    create(client, alice, "Done, late", due_date=TOMORROW.isoformat(), status="done")
    create(client, alice, "Todo, late", due_date=TOMORROW.isoformat())
    create(client, alice, "Still in time", due_date=(TOMORROW + timedelta(days=5)).isoformat())
    create(client, alice, "No due date")
    clock.today = TOMORROW + timedelta(days=1)  # the first two are now one day late

    # Act
    response = client.get(f"{TASKS}/overdue", headers=alice)

    # Assert: 200 also proves "/overdue" is not mistaken for a task id by the "/{task_id}" route.
    assert response.status_code == 200
    assert [t["title"] for t in response.json()] == ["Todo, late"]


def test_each_user_sees_only_their_own_overdue_tasks(
    client: TestClient, alice: dict[str, str], bob: dict[str, str], clock: Clock
) -> None:  # S-8
    # Arrange: both users have a late task, so a missing user filter would show both.
    create(client, alice, "Alice late", due_date=TOMORROW.isoformat())
    create(client, bob, "Bob late", due_date=TOMORROW.isoformat())
    clock.today = TOMORROW + timedelta(days=1)

    # Act and Assert
    assert [t["title"] for t in client.get(f"{TASKS}/overdue", headers=alice).json()] == ["Alice late"]
    assert [t["title"] for t in client.get(f"{TASKS}/overdue", headers=bob).json()] == ["Bob late"]


def test_summary_for_a_user_with_no_tasks_is_all_zeros(
    client: TestClient, alice: dict[str, str]
) -> None:  # S-9
    # Arrange: no tasks on purpose.

    # Act
    response = client.get(f"{TASKS}/summary", headers=alice)

    # Assert: zeros with 200, not a 404, because an empty account is normal.
    assert response.status_code == 200
    assert response.json() == {"todo": 0, "in_progress": 0, "done": 0, "overdue": 0, "total": 0}


def test_summary_counts_add_up(
    client: TestClient, alice: dict[str, str], bob: dict[str, str], clock: Clock
) -> None:  # S-10 and O-5
    # Arrange: a different count for each status, so a mixed-up count cannot pass by luck.
    create(client, alice, "a", due_date=TOMORROW.isoformat())
    create(client, alice, "b")
    create(client, alice, "c", status="in_progress")
    for title in ("d", "e", "f"):
        create(client, alice, title, status="done")
    create(client, bob, "not Alice's")
    clock.today = TOMORROW + timedelta(days=1)  # task "a" is now overdue

    # Act
    summary = client.get(f"{TASKS}/summary", headers=alice).json()

    # Assert: Bob's task is not counted, and overdue is extra, not part of the sum.
    assert summary == {"todo": 2, "in_progress": 1, "done": 3, "overdue": 1, "total": 6}
    assert summary["todo"] + summary["in_progress"] + summary["done"] == summary["total"]


@pytest.mark.parametrize(
    "path", [TASKS, f"{TASKS}/overdue", f"{TASKS}/summary", f"{TASKS}/1"]
)
def test_every_task_endpoint_needs_a_token(client: TestClient, path: str) -> None:  # O-7
    # Arrange: no headers on purpose, so there is no token.

    # Act
    response = client.get(path)

    # Assert: 401 in our error format, so the new endpoints are protected like the old ones.
    assert response.status_code == 401
    assert response.json()["success"] is False


def test_another_users_task_is_reported_as_not_found(
    client: TestClient, alice: dict[str, str], bob: dict[str, str]
) -> None:  # one user trying to reach another's data
    # Arrange
    created = client.post(TASKS, json={"title": "Private"}, headers=alice).json()

    # Act and Assert: 404, not 403, so Bob cannot find out which task ids exist.
    assert client.get(f"{TASKS}/{created['id']}", headers=bob).status_code == 404
    assert client.delete(f"{TASKS}/{created['id']}", headers=bob).status_code == 404
    # Alice's task survived Bob's attempt.
    assert client.get(f"{TASKS}/{created['id']}", headers=alice).status_code == 200


def test_health_reports_the_database_is_up(client: TestClient) -> None:
    # Arrange: nothing to set up; the test database is running.

    # Act
    response = client.get("/api/health")

    # Assert
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "reachable"}
