from datetime import date

from app.schemas.places import OpeningPeriod, OpeningPoint
from app.services.planner.hours import google_weekday, opening_windows

FRIDAY = date(2027, 2, 12)
SATURDAY = date(2027, 2, 13)


def period(open_day: int, open_hm: str, close_day: int | None, close_hm: str = "") -> OpeningPeriod:
    oh, om = (int(x) for x in open_hm.split(":"))
    close = None
    if close_day is not None:
        ch, cm = (int(x) for x in close_hm.split(":"))
        close = OpeningPoint(day=close_day, hour=ch, minute=cm)
    return OpeningPeriod(open=OpeningPoint(day=open_day, hour=oh, minute=om), close=close)


def test_google_weekday_starts_on_sunday() -> None:
    assert google_weekday(FRIDAY) == 5
    assert google_weekday(date(2027, 2, 14)) == 0  # Sunday


def test_unknown_hours_and_never_open() -> None:
    assert opening_windows(None, FRIDAY) is None
    assert opening_windows([], FRIDAY) == ()


def test_open_24_hours() -> None:
    assert opening_windows([period(0, "00:00", None)], FRIDAY) == ((0, 1440),)


def test_split_hours_on_the_day_only() -> None:
    periods = [period(5, "09:00", 5, "13:00"), period(5, "14:00", 5, "18:00")]
    assert opening_windows(periods, FRIDAY) == ((540, 780), (840, 1080))
    assert opening_windows(periods, SATURDAY) == ()  # closed on Saturdays


def test_a_period_crossing_midnight_covers_both_days() -> None:
    periods = [period(5, "18:00", 6, "02:00")]
    assert opening_windows(periods, FRIDAY) == ((1080, 1440),)
    assert opening_windows(periods, SATURDAY) == ((0, 120),)


def test_overlapping_periods_are_merged() -> None:
    periods = [period(5, "09:00", 5, "12:00"), period(5, "11:00", 5, "15:00")]
    assert opening_windows(periods, FRIDAY) == ((540, 900),)
