from collections.abc import Iterable
from datetime import date, datetime, time, timedelta
from typing import Protocol

from pydantic import PositiveInt

from sqlalchemy import DateTime, column, func, select, table
from sqlalchemy.engine import Engine

from app.core.clock import club_zone
from app.repositories.catalog import class_type, hall, trainer, users
from app.schemas.schedule import SessionSummary


class SessionRecord(SessionSummary):
    trainer_id: PositiveInt
    class_type_id: PositiveInt


class ScheduleRepository(Protocol):
    """Время начала передаётся в местном времени клуба со смещением UTC."""

    def list_sessions(self, day: date | None) -> Iterable[SessionRecord]:
        """При заданной дате вернуть только занятия этого дня."""
        ...

    def get_session(self, session_id: int) -> SessionRecord | None: ...


sessions = table("CLASS_SESSION", column("session_id"), column("trainer_id"), column("type_id"),
                 column("hall_id"), column("start_at", DateTime), column("duration_min"),
                 column("title"), column("description"), column("photo_url"))
booking = table("BOOKING", column("session_id"), column("status"))


class SqlSchedule:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def _load(self, day: date | None = None, key: int | None = None) -> list[SessionRecord]:
        c = sessions.c
        occupied = select(func.count()).select_from(booking).where(
            booking.c.session_id == c.session_id, booking.c.status != "cancelled"
        ).scalar_subquery()
        query = select(
            c.session_id.label("id"), c.start_at.label("starts_at"), c.duration_min, c.title, c.description, c.photo_url,
            c.trainer_id, c.type_id.label("class_type_id"), class_type.c.name.label("class_type"),
            users.c.full_name.label("trainer"), hall.c.name.label("hall"),
            (hall.c.capacity - occupied).label("free_seats"),
        ).select_from(
            sessions.join(trainer, trainer.c.trainer_id == c.trainer_id)
            .join(users, users.c.user_id == trainer.c.user_id)
            .join(hall, hall.c.hall_id == c.hall_id)
            .join(class_type, class_type.c.type_id == c.type_id)
        )
        if key is not None:
            query = query.where(c.session_id == key)
        if day is not None:
            query = query.where(c.start_at >= datetime.combine(day, time.min))
            if day < date.max:
                query = query.where(c.start_at < datetime.combine(day + timedelta(days=1), time.min))
        with self.engine.connect() as conn:
            return [
                SessionRecord.model_validate(dict(row) | {"starts_at": row.starts_at.replace(tzinfo=club_zone())})
                for row in conn.execute(query).mappings()
            ]

    def list_sessions(self, day: date | None) -> list[SessionRecord]:
        return self._load(day=day)

    def get_session(self, session_id: int) -> SessionRecord | None:
        rows = self._load(key=session_id)
        return rows[0] if rows else None
