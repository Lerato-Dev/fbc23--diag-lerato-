"""ADR-008: the API's "today" is the UTC date, not the computer's local date.

Every other test replaces "today" with a fixed date, so without this test the one
line that reads the real clock would never run, and nothing would notice if it
switched to local time.
"""

from datetime import UTC, date, datetime, timedelta, timezone

import pytest

from app import clock
from app.clock import utc_today

# 23:30 UTC on 2 December is already 01:30 on 3 December in South Africa (UTC+2):
# the one time of day when the two answers differ, so the test can tell them apart.
LATE_EVENING_UTC = datetime(2026, 12, 2, 23, 30, tzinfo=UTC)
SOUTH_AFRICA = timezone(timedelta(hours=2))


class FakeDatetime:
    """The real clock frozen at LATE_EVENING_UTC, on a laptop set to South African time."""

    @staticmethod
    def now(tz: timezone | None = None) -> datetime:
        if tz is None:
            # datetime.now() with no time zone gives the laptop's local time.
            return LATE_EVENING_UTC.astimezone(SOUTH_AFRICA).replace(tzinfo=None)
        return LATE_EVENING_UTC.astimezone(tz)


def test_today_is_the_utc_date_not_the_local_date(monkeypatch: pytest.MonkeyPatch) -> None:  # O-8
    # Arrange: freeze the clock at a moment when UTC and South Africa disagree on the date.
    monkeypatch.setattr(clock, "datetime", FakeDatetime)

    # Act
    today = utc_today()

    # Assert: still 2 December. datetime.now() without UTC would give 3 December,
    # and a task due on 2 December would wrongly be rejected as "in the past".
    assert today == date(2026, 12, 2)
