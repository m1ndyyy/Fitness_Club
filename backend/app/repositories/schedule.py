from collections.abc import Iterable
from datetime import date
from typing import Protocol

from pydantic import PositiveInt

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
