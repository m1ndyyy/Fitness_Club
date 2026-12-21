from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, NaiveDatetime, create_model

from app.schemas.bookings import Id, Reservation

Name = Annotated[str, Field(min_length=1, max_length=100)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, allow_inf_nan=False)


class Schedule(Input):
    name: Name


class ClassType(Input):
    name: Name
    description: str | None = None


class Hall(ClassType):
    capacity: Id
    is_available: bool = True
    unavailable_reason: str | None = Field(default=None, max_length=500)


class Trainer(Input):
    user_id: Id
    specialization: str = Field(min_length=1, max_length=150)
    experience_years: int | None = Field(default=None, ge=0, le=100)


class Membership(Input):
    name: Name
    price: Decimal = Field(ge=0, max_digits=10, decimal_places=2)
    visit_count: Id
    duration_days: int = Field(gt=0, le=365000)


class Session(Input):
    schedule_id: Id
    trainer_id: Id
    hall_id: Id
    type_id: Id
    title: str = Field(min_length=1, max_length=120)
    start_at: NaiveDatetime = Field(lt=datetime(2100, 1, 1), description="Местное время клуба без смещения UTC")
    duration_min: int = Field(gt=0, le=1440)
    description: str | None = None
    photo_url: str | None = Field(default=None, max_length=300)


class AdminReservation(Reservation):
    user_id: Id


class BookingChange(Input):
    status: Literal["cancelled"]


def patch_model(schema: type[Input]) -> type[BaseModel]:
    # Поле можно пропустить. Явный null разрешён только для необязательных значений.
    fields = {key: (field.rebuild_annotation(), None) for key, field in schema.model_fields.items()}
    return create_model(schema.__name__ + "Patch", __base__=Input, **fields)


def output_model(schema: type[Input], key: str) -> type[BaseModel]:
    fields = {key: (Id, ...)}
    if schema is Schedule:
        fields["created_at"] = (datetime, ...)
    return create_model("Admin" + schema.__name__, __base__=schema, **fields)
