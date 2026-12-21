from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.bookings import Id


class BookingRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    session_id: Id
    client_membership_id: Id


class BookingDecision(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    reason: str | None = Field(default=None, max_length=500)


class RescheduleOffer(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)
    session_id: Id
    reason: str | None = Field(default=None, max_length=500)


class RescheduleResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    accept: bool


class MembershipRequestCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    membership_id: Id


class MembershipRequestApproval(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    method: Literal["cash", "card", "transfer"]
    reference: str | None = Field(default=None, max_length=200)


class MembershipRequestDecision(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    reason: str | None = Field(default=None, max_length=500)


class BookingWorkflowItem(BaseModel):
    booking_id: Id
    user_id: Id
    client_name: str
    client_phone: str | None
    session_id: Id
    title: str
    starts_at: datetime
    hall: str
    membership_name: str
    booking_date: datetime
    workflow_status: str
    attendance: str
    reason: str | None
    original_session_id: int | None


class MembershipRequestItem(BaseModel):
    request_id: Id
    user_id: Id
    client_name: str | None = None
    client_phone: str | None = None
    membership_id: Id
    membership_name: str
    price: str
    visit_count: int
    duration_days: int
    status: str
    reason: str | None
    client_membership_id: int | None
    created_at: datetime


class NotificationItem(BaseModel):
    notification_id: Id
    category: str
    title: str
    message: str
    booking_id: int | None
    membership_request_id: int | None
    created_at: datetime
    read_at: datetime | None


class BookingHistoryItem(BaseModel):
    event_id: Id
    actor_id: int | None
    old_status: str | None
    new_status: str
    details: str | None
    created_at: datetime
