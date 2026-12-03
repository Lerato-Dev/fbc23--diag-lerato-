"""NR-2 through real HTTP and PostgreSQL: the status codes the brief asks for (S-4, S-5, S-6)."""

from datetime import timedelta

from fastapi.testclient import TestClient

from tests.api.conftest import Clock
from tests.conftest import TODAY, TOMORROW, YESTERDAY

TASKS = "/api/tasks"


def test_create_task_due_yesterday_returns_400(client: TestClient, alice: dict[str, str]) -> None:  # S-4
    response = client.post(
        TASKS, json={"title": "Too late", "due_date": YESTERDAY.isoformat()}, headers=alice
    )

    assert response.status_code == 400
    assert response.json()["message"] == "Due date cannot be in the past."
    # Nothing reached the database.
    assert client.get(TASKS, headers=alice).json()["total"] == 0


def test_create_task_due_today_returns_201(client: TestClient, alice: dict[str, str]) -> None:  # S-5
    response = client.post(
        TASKS, json={"title": "Due today", "due_date": TODAY.isoformat()}, headers=alice
    )

    assert response.status_code == 201
    assert response.json()["due_date"] == TODAY.isoformat()
    # Saved for real: it can be read back through its Location header.
    assert client.get(response.headers["Location"], headers=alice).status_code == 200


def test_title_update_on_an_overdue_task_returns_200(
    client: TestClient, alice: dict[str, str], clock: Clock
) -> None:  # S-6
    created = client.post(
        TASKS, json={"title": "Old name", "due_date": TOMORROW.isoformat()}, headers=alice
    ).json()
    # Time passes: the task was created on time, and is now two days overdue.
    clock.today = TOMORROW + timedelta(days=2)

    response = client.patch(f"{TASKS}/{created['id']}", json={"title": "New name"}, headers=alice)

    assert response.status_code == 200
    assert response.json()["title"] == "New name"
    assert response.json()["due_date"] == TOMORROW.isoformat()


def test_moving_a_due_date_into_the_past_returns_400(
    client: TestClient, alice: dict[str, str]
) -> None:  # O-4
    created = client.post(
        TASKS, json={"title": "Plan", "due_date": TOMORROW.isoformat()}, headers=alice
    ).json()

    response = client.patch(
        f"{TASKS}/{created['id']}", json={"due_date": YESTERDAY.isoformat()}, headers=alice
    )

    assert response.status_code == 400
    assert client.get(f"{TASKS}/{created['id']}", headers=alice).json()["due_date"] == (
        TOMORROW.isoformat()
    )


def test_due_date_in_the_wrong_format_returns_400(
    client: TestClient, alice: dict[str, str]
) -> None:  # own scenario: badly formed input
    # Rejected by the schema before the past-date rule runs; the message names the field.
    response = client.post(
        TASKS, json={"title": "Bad date", "due_date": "01/12/2026"}, headers=alice
    )

    assert response.status_code == 400
    assert "due_date" in response.json()["errors"]
