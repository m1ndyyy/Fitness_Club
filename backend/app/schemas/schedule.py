from datetime import date as Date
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, NonNegativeInt, PositiveInt


class ScheduleQuery(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    date: Date | None = Field(None, description="Дата по местному времени клуба")
    q: str | None = Field(None, min_length=1, description="Поиск по названию или типу занятия")
    trainer_id: PositiveInt | None = Field(None, description="Идентификатор тренера")
    class_type_id: PositiveInt | None = Field(None, description="Идентификатор типа занятия")
    hall_id: PositiveInt | None = Field(None, description="Идентификатор зала")
    sort: Literal["starts_at", "-starts_at", "title"] = Field(
        "starts_at", description="Порядок по времени начала, минус означает убывание"
    )
    limit: int = Field(20, ge=1, le=100, description="Размер страницы")
    offset: NonNegativeInt = Field(0, description="Число пропускаемых занятий")


class SessionSummary(BaseModel):
    id: PositiveInt
    starts_at: AwareDatetime = Field(description="Начало занятия со смещением UTC")
    description: str | None = None
    photo_url: str | None = None
    title: str = Field(min_length=1, max_length=120, description="Название занятия")
    duration_min: PositiveInt = Field(description="Продолжительность в минутах")
    class_type: str = Field(description="Тип занятия")
    trainer: str = Field(description="Имя тренера")
    hall: str = Field(description="Название зала")
    capacity: int | None = None
    free_seats: NonNegativeInt = Field(description="Свободные места")
    hall_available: bool = True
    hall_unavailable_reason: str | None = None


class SchedulePage(BaseModel):
    items: list[SessionSummary]
    total: NonNegativeInt = Field(description="Всего занятий до разбивки на страницы")
