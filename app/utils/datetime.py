from datetime import datetime, timedelta, timezone


def now():
    return datetime.now(tz=timezone.utc)


def get_tz(diff: int) -> timezone:
    return timezone(timedelta(hours=diff))
