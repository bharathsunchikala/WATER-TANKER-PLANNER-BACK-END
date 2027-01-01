from datetime import UTC, datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))


def now():
    """UTC without offset in storage for identical SQLite and PostgreSQL behavior."""
    return datetime.now(UTC).replace(tzinfo=None)


def utc(t):
    return t.replace(tzinfo=UTC)
