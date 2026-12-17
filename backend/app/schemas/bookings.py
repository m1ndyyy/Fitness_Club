from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, NonNegativeInt
from typing import Annotated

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


class Booking(BaseModel):
    booking_id: Id
    session_id: Id
    client_membership_id: Id
    booking_date: datetime
    status: str
    attendance_marked: bool
