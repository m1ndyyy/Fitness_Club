from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, NonNegativeInt, model_validator

from app.core.clock import club_now

Id = Annotated[int, Field(gt=0, le=2147483647)]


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
        if self.status == "active":
            today = club_now().date()
            if today > self.end_date:
                self.status = "expired"
            elif today < self.start_date:
                self.status = "pending"
            elif self.remaining_visits == 0:
                self.status = "exhausted"
        return self


class Booking(BaseModel):
    booking_id: Id
    session_id: Id
    client_membership_id: Id
    booking_date: datetime
    status: str
    attendance: Literal["pending", "attended", "no_show", "not_applicable"]
    marked_by: Id | None
