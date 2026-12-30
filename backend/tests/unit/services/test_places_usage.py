from datetime import UTC, date, datetime, timedelta, timezone

from app.services.places.usage import quota_day

IST = timezone(timedelta(hours=5, minutes=30))


def test_quota_day_follows_pacific_midnight() -> None:
    # Google's quota day starts at 08:00 UTC (midnight UTC-8), i.e. 13:30 in India.
    assert quota_day(datetime(2026, 12, 31, 7, 59, tzinfo=UTC)) == date(2026, 12, 30)
    assert quota_day(datetime(2026, 12, 31, 8, 0, tzinfo=UTC)) == date(2026, 12, 31)
    assert quota_day(datetime(2026, 12, 31, 13, 30, tzinfo=IST)) == date(2026, 12, 31)
    assert quota_day(datetime(2026, 12, 31, 13, 29, tzinfo=IST)) == date(2026, 12, 30)
