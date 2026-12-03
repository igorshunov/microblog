"""Time helpers: every stored timestamp is UTC."""

from datetime import UTC, datetime

EPOCH = datetime(1970, 1, 1, tzinfo=UTC)


def utcnow():
    return datetime.now(UTC)


def as_utc(value):
    """SQLite returns naive datetimes; every stored time is UTC."""
    return value if value is None or value.tzinfo else value.replace(tzinfo=UTC)


def to_utc_iso(value):
    value = as_utc(value)
    return value.isoformat() if value else None
