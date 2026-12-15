"""What "today" means for date checks.

Travellers live in many time zones while the server runs in UTC. We use the earliest date
anywhere on Earth (UTC-12), so a trip starting "today" is never rejected just because the
server's clock is already on tomorrow. Injected with Depends(), so tests can fix the date.
"""

from datetime import UTC, date, datetime, timedelta

EARLIEST_UTC_OFFSET = timedelta(hours=-12)


def today_anywhere() -> date:
    return (datetime.now(UTC) + EARLIEST_UTC_OFFSET).date()
