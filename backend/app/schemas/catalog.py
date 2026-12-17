from decimal import Decimal

from pydantic import BaseModel, Field, PositiveInt


class Trainer(BaseModel):
    trainer_id: PositiveInt
    name: str
    specialization: str | None
    description: str | None


class Hall(BaseModel):
    hall_id: PositiveInt
    name: str
    capacity: PositiveInt = Field(description="Вместимость зала")
    description: str | None


class ClassType(BaseModel):
    type_id: PositiveInt
    name: str
    description: str | None


class Membership(BaseModel):
    membership_id: PositiveInt
    name: str
    price: Decimal = Field(ge=0, max_digits=10, decimal_places=2, description="Стоимость тарифа")
    visit_count: PositiveInt = Field(description="Количество посещений")
    duration_days: PositiveInt = Field(description="Срок действия в днях")
