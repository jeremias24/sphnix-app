from datetime import UTC, datetime, timedelta, timezone

from core.config import settings


def _tz() -> timezone:
    sign = -1 if settings.TZ_OFFSET.startswith("-") else 1
    hours, _, minutes = settings.TZ_OFFSET.lstrip("+-").partition(":")
    return timezone(sign * timedelta(hours=int(hours), minutes=int(minutes or 0)))


LOCAL_TZ = _tz()


def local_iso(value: datetime | None) -> str | None:
    """Stored times are UTC (each DB session runs SET time_zone = '+00:00'). Tortoise
    models return them tz-aware; raw SQL returns them naive, so naive means UTC.
    Sent to the app in TZ_OFFSET, e.g. 2026-11-29T12:00:00+08:00."""
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(LOCAL_TZ).isoformat(timespec="seconds")


def epoch_iso(seconds: float) -> str:
    return datetime.fromtimestamp(seconds, LOCAL_TZ).isoformat(timespec="seconds")


def now_iso() -> str:
    return datetime.now(LOCAL_TZ).isoformat(timespec="seconds")


def utcnow() -> datetime:
    return datetime.now(UTC)
