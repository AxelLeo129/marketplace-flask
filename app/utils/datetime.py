from datetime import datetime, timedelta, timezone


def now():
    return datetime.now(tz=timezone.utc)


def get_tz(diff: int) -> timezone:
    return timezone(timedelta(hours=diff))


def as_utc(value: datetime | None) -> datetime | None:
    """
    Normaliza una fecha a UTC con zona horaria.

    PyMongo devuelve las fechas sin zona (naive) aunque se guarden en UTC;
    compararlas con `now()` sin normalizar lanza TypeError.
    """
    if value is None:
        return None
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value
