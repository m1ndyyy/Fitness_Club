from datetime import datetime, timedelta, timezone

from app.core.config import settings


def club_zone() -> timezone:
    return timezone(timedelta(minutes=settings.club_utc_offset_minutes))


def club_now() -> datetime:
    """Время клуба для столбцов DATETIME без часового пояса."""
    return datetime.now(club_zone()).replace(tzinfo=None)
