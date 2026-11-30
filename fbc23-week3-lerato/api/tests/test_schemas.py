"""Edge-validation tests: bad input is stopped by the schemas before reaching any service."""

import pytest
from pydantic import ValidationError

from app.schemas.auth import RegisterRequest
from app.schemas.task import TaskCreate, TaskUpdate


@pytest.mark.parametrize(
    "payload",
    [
        {"email": "not-an-email", "password": "longenough"},
        {"email": "ok@example.com", "password": "short"},
    ],
    ids=["invalid-email", "password-under-8"],
)
def test_register_rejects_bad_input(payload: dict) -> None:  # FR-1 (400)
    with pytest.raises(ValidationError):
        RegisterRequest(**payload)


@pytest.mark.parametrize("title", ["", "   ", "x" * 101], ids=["empty", "blank", "too-long"])
def test_task_title_must_be_1_to_100_characters(title: str) -> None:  # FR-3 (400)
    with pytest.raises(ValidationError):
        TaskCreate(title=title)


def test_task_status_must_be_a_known_value() -> None:  # FR-3 (400)
    with pytest.raises(ValidationError):
        TaskCreate(title="ok", status="finished")


def test_update_needs_at_least_one_field() -> None:  # FR-6 (400)
    with pytest.raises(ValidationError):
        TaskUpdate()


def test_update_cannot_null_the_title() -> None:  # FR-6 (400)
    with pytest.raises(ValidationError):
        TaskUpdate(title=None)
