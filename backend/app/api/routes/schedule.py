from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import PositiveInt

from app.repositories.schedule import ScheduleRepository
from app.schemas.schedule import SchedulePage, ScheduleQuery, SessionSummary
from app.services.schedule import ScheduleService

router = APIRouter(
    prefix="/sessions",
    tags=["Расписание"],
    responses={503: {"description": "Источник расписания недоступен"}},
)


def get_schedule_repository() -> ScheduleRepository | None:
    # Подключим реализацию SQLAlchemy после получения схемы БД.
    return None


Repository = Annotated[ScheduleRepository | None, Depends(get_schedule_repository)]


def schedule_service(repository: ScheduleRepository | None) -> ScheduleService:
    if repository is None:
        raise HTTPException(503, "Расписание временно недоступно")
    return ScheduleService(repository)


@router.get("", summary="Найти занятия", response_description="Страница расписания")
def list_sessions(
    query: Annotated[ScheduleQuery, Query()], repository: Repository
) -> SchedulePage:
    """Поиск по части названия или типа занятия без учёта регистра. Фильтры применяются совместно."""
    return schedule_service(repository).search(query)


@router.get(
    "/{session_id}",
    summary="Получить карточку занятия",
    response_description="Сведения о занятии",
    responses={404: {"description": "Занятие не найдено"}},
)
def get_session(session_id: PositiveInt, repository: Repository) -> SessionSummary:
    session = schedule_service(repository).get(session_id)
    if session is None:
        raise HTTPException(404, "Занятие не найдено")
    return session
