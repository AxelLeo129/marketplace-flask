from datetime import datetime, timedelta, timezone


# Zona horaria del negocio (Panamá, UTC-5): define qué es "hoy" para horarios y reportes
LOCAL_UTC_OFFSET = -5


def now():
    return datetime.now(tz=timezone.utc)


def get_tz(diff: int) -> timezone:
    return timezone(timedelta(hours=diff))


def local_now() -> datetime:
    """Fecha y hora actual en la zona del negocio."""
    return now().astimezone(get_tz(LOCAL_UTC_OFFSET))


def local_day_start(days_ago: int = 0) -> datetime:
    """Medianoche (hora local) de hoy, o de hace `days_ago` días."""
    midnight = local_now().replace(hour=0, minute=0, second=0, microsecond=0)
    return midnight - timedelta(days=days_ago)


def as_utc(value: datetime | None) -> datetime | None:
    """
    Normaliza una fecha a UTC con zona horaria.

    PyMongo devuelve las fechas sin zona (naive) aunque se guarden en UTC;
    compararlas con `now()` sin normalizar lanza TypeError.
    """
    if value is None:
        return None
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value
