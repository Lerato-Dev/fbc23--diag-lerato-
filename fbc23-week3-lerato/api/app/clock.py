"""The only place the application reads the real clock (ADR-008).

Services receive "today" as a value instead of calling this themselves, so tests
can pass in a fixed date.
"""

from datetime import UTC, date, datetime


def utc_today() -> date:
    # UTC, not the server's local time zone, so the answer is the same on a
    # laptop in South Africa and in a Docker container set to UTC.
    return datetime.now(UTC).date()
