"""The user's week."""

from datetime import date, timedelta

from c_application.utils.recurrence_input import WEEK_STARTS

WEEK: int = 7


def first_of_week(day: date, week_start: str) -> date:
    """The first day of the week ``day`` is in, for who starts theirs on
    ``week_start`` (the preference)."""
    return day - timedelta(days=(day.weekday() - WEEK_STARTS[week_start]) % WEEK)
