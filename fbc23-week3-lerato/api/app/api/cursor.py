"""NR-1 (ADR-009): the cursor as the client sees it, a short URL-safe string.

The client never builds a cursor. It copies `next_cursor` from one page into
`?cursor=` for the next, so the format is ours to change. Inside it is base64 of
JSON, for example {"d": "2026-12-15", "i": 42}: the due date and id of the last
task on the page.

A cursor gives no access the user does not already have: every query still filters
by the signed-in user's id, so an edited cursor can only move within their own tasks.
"""

import base64
from datetime import date
from typing import Annotated

from fastapi import Query
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, Field

from app.domain import MAX_TASK_ID
from app.services.interfaces import TaskCursor

INVALID_CURSOR_MESSAGE = "Invalid cursor. Send the next_cursor value from the previous page."


class _CursorData(BaseModel):
    # Short keys keep the string in the URL short.
    d: date | None
    i: int = Field(ge=1, le=MAX_TASK_ID)


def encode_cursor(cursor: TaskCursor | None) -> str | None:
    """Bookmark -> text: turns the last task's due date and id into next_cursor.

    Runs on the way back to the client. Example:
    (2026-12-04, id 2) -> {"d":"2026-12-04","i":2} -> "eyJkIjoiMjAyNi0xMi0wNCIsImkiOjJ9"
    """
    # No bookmark means there is no next page, so the client gets next_cursor: null.
    if cursor is None:
        return None
    # JSON first, because base64 works on bytes, not on a date and a number.
    raw = _CursorData(d=cursor.due_date, i=cursor.id).model_dump_json().encode()
    # The "=" padding is removed so the cursor needs no escaping in a URL.
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")

# bookmark
def decode_cursor(token: str) -> TaskCursor:
    """Text -> bookmark: the opposite of encode_cursor.

    Runs when the client sends ?cursor= back. Raises ValueError for anything this
    API did not issue (bad base64, bad JSON, bad values), which becomes a 400.
    """
    # Put back the "=" padding encode_cursor removed: base64 needs a length that is
    # a multiple of 4.
    padded = token + "=" * (-len(token) % 4)
    # binascii.Error and pydantic's ValidationError are both ValueErrors.
    raw = base64.urlsafe_b64decode(padded)
    # Checks the values, not only the shape: a real date (or null) and an id the
    # database can hold. Text from a URL can never be trusted.
    data = _CursorData.model_validate_json(raw)
    return TaskCursor(due_date=data.d, id=data.i)


def get_after_cursor(
    cursor: Annotated[str | None, Query(description="next_cursor from the previous page")] = None,
) -> TaskCursor | None:
    """FastAPI dependency: the ?cursor= query parameter, decoded and checked at the boundary.

    The route depends on it, so FastAPI runs it first: a broken cursor is stopped
    here and never reaches the service.
    """
    # No cursor means the client wants the first page.
    if cursor is None:
        return None
    try:
        return decode_cursor(cursor)
    except ValueError as exc:
        # Raised as a validation error so the client gets the same 400 shape as a bad
        # limit: {"errors": {"cursor": "..."}} (ADR-006).
        raise RequestValidationError(
            [{"type": "value_error", "loc": ("query", "cursor"), "msg": INVALID_CURSOR_MESSAGE}]
        ) from exc
