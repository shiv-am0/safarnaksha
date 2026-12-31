"""Google's weekly opening hours → the solver's opening windows on one date.

Google numbers days 0 = Sunday … 6 = Saturday; Python's date.weekday() has 0 = Monday.
A period may cross midnight (open Fri 18:00, close Sat 02:00): Friday gets 18:00 to 24:00 and
Saturday 00:00 to 02:00. A period with no close means "open 24 hours".
"""

from datetime import date

from app.schemas.places import OpeningPeriod
from app.services.solver.models import MINUTES_PER_DAY, Window


def google_weekday(day: date) -> int:
    return (day.weekday() + 1) % 7


def opening_windows(periods: list[OpeningPeriod] | None, day: date) -> tuple[Window, ...] | None:
    """None: hours unknown (the solver treats the place as open; critics warn).
    (): closed that day. Otherwise sorted, non-overlapping (open, close) minutes."""
    if periods is None:
        return None
    if any(period.close is None for period in periods):
        return ((0, MINUTES_PER_DAY),)
    weekday = google_weekday(day)
    windows: list[Window] = []
    for period in periods:
        assert period.close is not None  # noqa: S101  # 24-hour periods returned above
        opens = period.open.hour * 60 + period.open.minute
        closes = period.close.hour * 60 + period.close.minute
        same_day = period.close.day == period.open.day and closes > opens
        if period.open.day == weekday:
            windows.append((opens, closes if same_day else MINUTES_PER_DAY))
        elif period.close.day == weekday and not same_day and closes > 0:
            windows.append((0, closes))  # opened the day before, still open after midnight
    return _merge(windows)


def _merge(windows: list[Window]) -> tuple[Window, ...]:
    merged: list[Window] = []
    for start, end in sorted(windows):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return tuple(merged)
