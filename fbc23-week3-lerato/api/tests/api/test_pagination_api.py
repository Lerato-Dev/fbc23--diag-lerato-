"""NR-1 through real HTTP and PostgreSQL: the 400s (S-3), the boundaries, and the real LIMIT/OFFSET SQL."""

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


def test_page_two_comes_from_the_real_sql(client: TestClient, alice: dict[str, str]) -> None:  # S-1
    # The unit test checks the fake's list slice; only this test runs the real
    # ORDER BY ... LIMIT 3 OFFSET 3 against PostgreSQL.
    add_tasks(client, alice, 7)

    body = client.get(f"{TASKS}?limit=3&offset=3", headers=alice).json()

    assert [t["title"] for t in body["items"]] == ["Task 4", "Task 5", "Task 6"]
    assert (body["total"], body["limit"], body["offset"]) == (7, 3, 3)


@pytest.mark.parametrize("query", ["limit=0", "limit=51", "offset=-1"])
def test_out_of_range_limit_or_offset_returns_400(
    client: TestClient, alice: dict[str, str], query: str
) -> None:  # S-3
    response = client.get(f"{TASKS}?{query}", headers=alice)

    assert response.status_code == 400
    # A clear message: the field that was wrong is named.
    field = query.split("=")[0]
    assert field in response.json()["errors"]


@pytest.mark.parametrize("limit", [1, 50])
def test_limits_exactly_on_the_boundary_are_accepted(
    client: TestClient, alice: dict[str, str], limit: int
) -> None:  # O-1
    assert client.get(f"{TASKS}?limit={limit}", headers=alice).status_code == 200


def test_a_limit_that_is_not_a_number_returns_400(client: TestClient, alice: dict[str, str]) -> None:  # O-6
    response = client.get(f"{TASKS}?limit=abc", headers=alice)

    assert response.status_code == 400
    assert "limit" in response.json()["errors"]


def test_status_filter_and_pagination_together(client: TestClient, alice: dict[str, str]) -> None:  # O-2
    add_tasks(client, alice, 4, status="done")
    add_tasks(client, alice, 3, status="todo")

    body = client.get(f"{TASKS}?status=done&limit=2", headers=alice).json()

    assert len(body["items"]) == 2
    assert {t["status"] for t in body["items"]} == {"done"}
    assert body["total"] == 4
