from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, NonNegativeInt, model_validator

from app.core.clock import club_now

Id = Annotated[int, Field(gt=0, le=2147483647)]


def effective_membership_status(
    status: str, start_date: date, end_date: date, remaining_visits: int,
) -> str:
    if status != "active":
        return status
    today = club_now().date()
    if today > end_date:
        return "expired"
    if today < start_date:
        return "pending"
    if remaining_visits == 0:
        return "exhausted"
    return status


class Purchase(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    membership_id: Id


class Reservation(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    session_id: Id
    client_membership_id: Id


class ClientMembership(BaseModel):
    client_membership_id: Id
    membership_id: Id
    start_date: date
    end_date: date
    remaining_visits: NonNegativeInt
    status: str


    @model_validator(mode="after")
    def current_status(self) -> "ClientMembership":
        self.status = effective_membership_status(
            self.status, self.start_date, self.end_date, self.remaining_visits,
        )
        return self


class Booking(BaseModel):
    booking_id: Id
    session_id: Id
    client_membership_id: Id
    booking_date: datetime
    status: str
    attendance: Literal["pending", "attended", "no_show", "not_applicable"]
    marked_by: Id | None
