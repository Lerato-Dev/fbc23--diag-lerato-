"""NR-1: turning a cursor into the string the client sees, and back (ADR-009)."""

from datetime import date

import pytest

from fastapi.exceptions import RequestValidationError

from app.api.cursor import INVALID_CURSOR_MESSAGE, decode_cursor, encode_cursor, get_after_cursor
from app.services.interfaces import TaskCursor


@pytest.mark.parametrize(
    "cursor",
    [TaskCursor(due_date=date(2026, 12, 15), id=42), TaskCursor(due_date=None, id=7)],
)
def test_a_cursor_survives_the_round_trip(cursor: TaskCursor) -> None:
    # Arrange: one dated and one undated task, the two shapes a cursor can have.

    # Act
    token = encode_cursor(cursor)

    # Assert: the client gets a plain, URL-safe string and can send it straight back.
    assert token is not None
    assert token.replace("-", "").replace("_", "").isalnum()
    assert decode_cursor(token) == cursor


def test_no_cursor_encodes_to_none() -> None:
    # Arrange, Act and Assert: on the last page there is nothing to encode.
    assert encode_cursor(None) is None


@pytest.mark.parametrize(
    "token",
    [
        "not-a-cursor",  # not base64 of JSON
        "eyJ4IjogMX0",  # base64 of {"x": 1}: valid JSON, wrong fields
        "eyJkIjogIjIwMjYtMTMtMDEiLCAiaSI6IDF9",  # month 13
        "eyJkIjogbnVsbCwgImkiOiAwfQ",  # id 0: ids start at 1
        "eyJkIjogbnVsbCwgImkiOiA5OTk5OTk5OTk5OX0",  # id too big for the database
    ],
)
def test_a_broken_or_edited_cursor_is_rejected(token: str) -> None:
    # Arrange: each token is something a client could send by mistake or by hand.

    # Act and Assert: ValueError, which the route turns into a 400.
    with pytest.raises(ValueError):
        decode_cursor(token)


# get_after_cursor is a plain function, so it can be called directly here, without
# HTTP or a database. The API tests check the same thing end to end.


def test_no_cursor_means_the_first_page() -> None:
    # Arrange, Act and Assert: the client's first request sends no cursor.
    assert get_after_cursor(None) is None


def test_a_valid_cursor_is_decoded_for_the_service() -> None:
    # Arrange: a cursor exactly as the API would hand it out.
    cursor = TaskCursor(due_date=date(2026, 12, 4), id=2)
    token = encode_cursor(cursor)
    assert token is not None

    # Act
    result = get_after_cursor(token)

    # Assert
    assert result == cursor


def test_a_broken_cursor_becomes_a_validation_error_for_the_cursor_field() -> None:
    # Arrange: text the API never issued.

    # Act
    with pytest.raises(RequestValidationError) as caught:
        get_after_cursor("not-a-cursor")

    # Assert: "query", "cursor" is what makes the error handler name the field, so
    # the client gets {"errors": {"cursor": ...}} with a 400.
    error = caught.value.errors()[0]
    assert error["loc"] == ("query", "cursor")
    assert error["msg"] == INVALID_CURSOR_MESSAGE
