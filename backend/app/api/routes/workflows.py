from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.auth import current_user, require_roles
from app.api.routes.bookings import Client, Database
from app.repositories import workflows as repository
from app.schemas.auth import Profile, Role
from app.schemas.bookings import Reservation
from app.schemas.workflows import (
    BookingDecision,
    BookingHistoryItem,
    BookingRequest,
    BookingWorkflowItem,
    MembershipRequestApproval,
    MembershipRequestCreate,
    MembershipRequestDecision,
    MembershipRequestItem,
    NotificationItem,
    RescheduleOffer,
    RescheduleResponse,
)
from app.services import workflows

router = APIRouter(tags=["Заявки и уведомления"])
Staff = Annotated[Profile, Depends(require_roles(Role.ADMIN, Role.MANAGER))]
SignedIn = Annotated[Profile, Depends(current_user)]


@router.post("/me/booking-requests", status_code=201, response_model=BookingWorkflowItem)
def request_booking(data: BookingRequest, client: Client, engine: Database) -> BookingWorkflowItem:
    result = workflows.request_booking(
        engine, client.user_id, Reservation.model_validate(data.model_dump()),
    )
    row = next(
        item for item in repository.client_booking_requests(engine, client.user_id)
        if item["booking_id"] == result["booking_id"]
    )
    return BookingWorkflowItem.model_validate(row)


@router.get("/me/booking-requests", response_model=list[BookingWorkflowItem])
def client_bookings(client: Client, engine: Database) -> list[BookingWorkflowItem]:
    return [
        BookingWorkflowItem.model_validate(row)
        for row in repository.client_booking_requests(engine, client.user_id)
    ]


@router.delete("/me/booking-requests/{booking_id}", status_code=204)
def cancel_booking(booking_id: int, client: Client, engine: Database) -> None:
    workflows.cancel_booking_request(engine, client.user_id, booking_id)


@router.post("/me/booking-requests/{booking_id}/reschedule-response", status_code=204)
def respond_to_reschedule(
    booking_id: int, data: RescheduleResponse, client: Client, engine: Database,
) -> None:
    workflows.respond_reschedule(engine, client.user_id, booking_id, data)


@router.post("/me/membership-requests", status_code=201, response_model=MembershipRequestItem)
def request_membership(
    data: MembershipRequestCreate, client: Client, engine: Database,
) -> MembershipRequestItem:
    row = workflows.request_membership(engine, client.user_id, data.membership_id)
    matching = next(
        item for item in repository.client_membership_requests(engine, client.user_id)
        if item["request_id"] == row["request_id"]
    )
    return MembershipRequestItem.model_validate(
        dict(matching) | {"price": str(matching["price"])},
    )


@router.get("/me/membership-requests", response_model=list[MembershipRequestItem])
def client_membership_requests(client: Client, engine: Database) -> list[MembershipRequestItem]:
    return [
        MembershipRequestItem.model_validate(dict(row) | {"price": str(row["price"])})
        for row in repository.client_membership_requests(engine, client.user_id)
    ]


def _notifications(engine, user_id: int) -> list[NotificationItem]:
    workflows.refresh_automatic_notifications(engine, user_id)
    return [
        NotificationItem.model_validate(row)
        for row in repository.notifications(engine, user_id)
    ]


@router.get("/me/notifications", response_model=list[NotificationItem])
def client_notifications(client: Client, engine: Database) -> list[NotificationItem]:
    return _notifications(engine, client.user_id)


@router.put("/me/notifications/{notification_id}/read", status_code=204)
def read_client_notification(
    notification_id: int, client: Client, engine: Database,
) -> None:
    workflows.mark_notification_read(engine, client.user_id, notification_id)


@router.get("/staff/notifications", response_model=list[NotificationItem])
def staff_notifications(staff: Staff, engine: Database) -> list[NotificationItem]:
    return _notifications(engine, staff.user_id)


@router.put("/staff/notifications/{notification_id}/read", status_code=204)
def read_staff_notification(
    notification_id: int, staff: Staff, engine: Database,
) -> None:
    workflows.mark_notification_read(engine, staff.user_id, notification_id)


@router.get("/notifications", response_model=list[NotificationItem])
def notifications_for_user(user: SignedIn, engine: Database) -> list[NotificationItem]:
    return _notifications(engine, user.user_id)


@router.put("/notifications/{notification_id}/read", status_code=204)
def read_notification(
    notification_id: int, user: SignedIn, engine: Database,
) -> None:
    workflows.mark_notification_read(engine, user.user_id, notification_id)


@router.get("/staff/booking-requests", response_model=list[BookingWorkflowItem])
def staff_booking_requests(
    staff: Staff, engine: Database,
    status: Annotated[str | None, Query(max_length=30)] = None,
) -> list[BookingWorkflowItem]:
    return [
        BookingWorkflowItem.model_validate(row)
        for row in repository.booking_requests(engine, status)
    ]


@router.get("/staff/booking-requests/{booking_id}/history",
            response_model=list[BookingHistoryItem])
def staff_booking_history(
    booking_id: int, staff: Staff, engine: Database,
) -> list[BookingHistoryItem]:
    if not any(row["booking_id"] == booking_id for row in repository.booking_requests(engine)):
        raise HTTPException(404, "Запись не найдена")
    return [
        BookingHistoryItem.model_validate(row)
        for row in repository.booking_history(engine, booking_id)
    ]


@router.post("/staff/booking-requests/{booking_id}/approve",
             response_model=BookingWorkflowItem)
def staff_approve_booking(
    booking_id: int, staff: Staff, engine: Database,
) -> BookingWorkflowItem:
    workflows.approve_booking(engine, staff.user_id, booking_id)
    row = next(
        item for item in repository.booking_requests(engine)
        if item["booking_id"] == booking_id
    )
    return BookingWorkflowItem.model_validate(row)


@router.post("/staff/booking-requests/{booking_id}/reject", status_code=204)
def staff_reject_booking(
    booking_id: int, data: BookingDecision, staff: Staff, engine: Database,
) -> None:
    workflows.reject_booking(engine, staff.user_id, booking_id, data)


@router.post("/staff/booking-requests/{booking_id}/cancel", status_code=204)
def staff_cancel_booking(
    booking_id: int, data: BookingDecision, staff: Staff, engine: Database,
) -> None:
    workflows.staff_cancel_booking(engine, staff.user_id, booking_id, data)


@router.post("/staff/booking-requests/{booking_id}/reschedule", status_code=204)
def staff_offer_reschedule(
    booking_id: int, data: RescheduleOffer, staff: Staff, engine: Database,
) -> None:
    workflows.offer_reschedule(engine, staff.user_id, booking_id, data)


@router.get("/staff/membership-requests", response_model=list[MembershipRequestItem])
def staff_membership_requests(
    staff: Staff, engine: Database,
    status: Annotated[str | None, Query(max_length=20)] = None,
) -> list[MembershipRequestItem]:
    return [
        MembershipRequestItem.model_validate(dict(row) | {"price": str(row["price"])})
        for row in repository.membership_requests(engine, status)
    ]


@router.post("/staff/membership-requests/{request_id}/approve")
def staff_approve_membership(
    request_id: int, data: MembershipRequestApproval, staff: Staff, engine: Database,
) -> dict:
    return workflows.approve_membership_request(
        engine, staff.user_id, request_id, data,
    )


@router.post("/staff/membership-requests/{request_id}/reject", status_code=204)
def staff_reject_membership(
    request_id: int, data: MembershipRequestDecision, staff: Staff, engine: Database,
) -> None:
    workflows.reject_membership_request(engine, staff.user_id, request_id, data)
