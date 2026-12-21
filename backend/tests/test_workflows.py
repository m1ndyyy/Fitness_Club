from datetime import timedelta

import httpx
import pytest
from sqlalchemy.engine import Engine

from app.core.clock import club_now
from app.repositories.bookings import transaction
from app.repositories.schedule import SqlSchedule
from tests.booking_helpers import auth, buy

pytestmark = pytest.mark.anyio


async def test_booking_request_confirmation_cancellation_and_notifications(
    client: httpx.AsyncClient, db: Engine,
) -> None:
    card_id = await buy(client, user=1)
    requested = await client.post(
        "/api/v1/me/booking-requests",
        headers=auth(1),
        json={"session_id": 1, "client_membership_id": card_id},
    )
    assert requested.status_code == 201
    booking_id = requested.json()["booking_id"]
    assert requested.json()["workflow_status"] == "pending"
    assert requested.json()["hall"] == "А"

    bookings = await client.get("/api/v1/staff/booking-requests?status=pending", headers=auth(4))
    assert bookings.status_code == 200
    assert bookings.json()[0]["booking_id"] == booking_id
    assert (await client.get("/api/v1/staff/notifications", headers=auth(4))).json()[0]["category"] == "booking"
    assert (await client.get("/api/v1/me/memberships", headers=auth(1))).json()[0]["remaining_visits"] == 2

    approved = await client.post(
        f"/api/v1/staff/booking-requests/{booking_id}/approve", headers=auth(4),
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["workflow_status"] == "confirmed"
    assert (await client.get("/api/v1/me/memberships", headers=auth(1))).json()[0]["remaining_visits"] == 1
    client_notifications = (
        await client.get("/api/v1/me/notifications", headers=auth(1))
    ).json()
    assert any(item["title"] == "Запись подтверждена" for item in client_notifications)
    assert (await client.post(
        f"/api/v1/staff/booking-requests/{booking_id}/approve", headers=auth(4),
    )).status_code == 409

    history = await client.get(
        f"/api/v1/staff/booking-requests/{booking_id}/history", headers=auth(4),
    )
    assert [item["new_status"] for item in history.json()] == ["pending", "confirmed"]

    cancelled = await client.delete(
        f"/api/v1/me/booking-requests/{booking_id}", headers=auth(1),
    )
    assert cancelled.status_code == 204
    assert (await client.get("/api/v1/me/memberships", headers=auth(1))).json()[0]["remaining_visits"] == 2


async def test_reschedule_offer_is_accepted_by_client(
    client: httpx.AsyncClient, db: Engine,
) -> None:
    card_id = await buy(client, user=1)
    request = await client.post(
        "/api/v1/me/booking-requests", headers=auth(1),
        json={"session_id": 1, "client_membership_id": card_id},
    )
    booking_id = request.json()["booking_id"]
    await client.post(f"/api/v1/staff/booking-requests/{booking_id}/approve", headers=auth(4))

    offered = await client.post(
        f"/api/v1/staff/booking-requests/{booking_id}/reschedule",
        headers=auth(4), json={"session_id": 2, "reason": "Освободилось удобное время"},
    )
    assert offered.status_code == 204
    pending = (await client.get("/api/v1/me/booking-requests", headers=auth(1))).json()[0]
    assert pending["workflow_status"] == "reschedule_offered"
    assert pending["session_id"] == 2

    response = await client.post(
        f"/api/v1/me/booking-requests/{booking_id}/reschedule-response",
        headers=auth(1), json={"accept": True},
    )
    assert response.status_code == 204
    final = (await client.get("/api/v1/me/booking-requests", headers=auth(1))).json()[0]
    assert final["workflow_status"] == "confirmed"
    assert final["session_id"] == 2
    assert (await client.get("/api/v1/me/memberships", headers=auth(1))).json()[0]["remaining_visits"] == 1


async def test_reschedule_offer_holds_target_seat_until_client_decides(
    client: httpx.AsyncClient, db: Engine,
) -> None:
    with db.begin() as connection:
        connection.exec_driver_sql("UPDATE HALL SET capacity=2 WHERE hall_id=3")
        connection.exec_driver_sql("ALTER TABLE CLASS_SESSION ADD COLUMN trainer_id INT")
        connection.exec_driver_sql("ALTER TABLE CLASS_SESSION ADD COLUMN type_id INT")
        connection.exec_driver_sql("ALTER TABLE CLASS_SESSION ADD COLUMN duration_min INT DEFAULT 45")
        connection.exec_driver_sql("ALTER TABLE CLASS_SESSION ADD COLUMN description TEXT")
        connection.exec_driver_sql("ALTER TABLE CLASS_SESSION ADD COLUMN photo_url TEXT")
        connection.exec_driver_sql(
            "CREATE TABLE TRAINER (trainer_id INTEGER PRIMARY KEY, user_id INT)"
        )
        connection.exec_driver_sql("INSERT INTO TRAINER VALUES (1, 4)")
        connection.exec_driver_sql(
            "CREATE TABLE CLASS_TYPE (type_id INTEGER PRIMARY KEY, name TEXT)"
        )
        connection.exec_driver_sql("INSERT INTO CLASS_TYPE VALUES (1, 'Силовая')")
        connection.exec_driver_sql(
            "UPDATE CLASS_SESSION SET trainer_id=1, type_id=1 WHERE session_id IN (1, 2)"
        )
    owner_card = await buy(client, user=1)
    other_card = await buy(client, user=2)
    owner_request = await client.post(
        "/api/v1/me/booking-requests", headers=auth(1),
        json={"session_id": 1, "client_membership_id": owner_card},
    )
    booking_id = owner_request.json()["booking_id"]
    await client.post(
        f"/api/v1/staff/booking-requests/{booking_id}/approve", headers=auth(4),
    )
    other_request = await client.post(
        "/api/v1/me/booking-requests", headers=auth(2),
        json={"session_id": 2, "client_membership_id": other_card},
    )
    assert other_request.status_code == 201
    assert SqlSchedule(db).get_session(2).free_seats == 1

    offered = await client.post(
        f"/api/v1/staff/booking-requests/{booking_id}/reschedule",
        headers=auth(4), json={"session_id": 2},
    )
    assert offered.status_code == 204
    assert SqlSchedule(db).get_session(2).free_seats == 0
    with db.connect() as connection:
        original_session = connection.exec_driver_sql(
            "SELECT session_id FROM BOOKING WHERE booking_id=?", (booking_id,),
        ).scalar_one()
    assert original_session == 1

    with transaction(db, write=False) as repository:
        occupied, duplicate = repository.occupancy(2, owner=3)
    assert occupied == 2
    assert not duplicate

    declined = await client.post(
        f"/api/v1/me/booking-requests/{booking_id}/reschedule-response",
        headers=auth(1), json={"accept": False},
    )
    assert declined.status_code == 204
    with db.connect() as connection:
        original_session = connection.exec_driver_sql(
            "SELECT session_id FROM BOOKING WHERE booking_id=?", (booking_id,),
        ).scalar_one()
    assert original_session == 1
    assert SqlSchedule(db).get_session(2).free_seats == 1

    with transaction(db, write=False) as repository:
        occupied, duplicate = repository.occupancy(2, owner=3)
    assert occupied == 1
    assert not duplicate


async def test_attendance_completes_confirmed_workflow_and_notifies_client(
    client: httpx.AsyncClient, db: Engine,
) -> None:
    card_id = await buy(client, user=1)
    request = await client.post(
        "/api/v1/me/booking-requests", headers=auth(1),
        json={"session_id": 1, "client_membership_id": card_id},
    )
    booking_id = request.json()["booking_id"]
    await client.post(f"/api/v1/staff/booking-requests/{booking_id}/approve", headers=auth(4))
    with db.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE CLASS_SESSION SET start_at=? WHERE session_id=1",
            (club_now().replace(tzinfo=None),),
        )

    marked = await client.put(
        f"/api/v1/staff/visits/{booking_id}/attendance?outcome=attended",
        headers=auth(4),
    )
    assert marked.status_code == 200
    assert marked.json()["status"] == "completed"
    history = await client.get(
        f"/api/v1/staff/booking-requests/{booking_id}/history", headers=auth(4),
    )
    assert history.json()[-1]["new_status"] == "completed"
    notifications = (await client.get("/api/v1/notifications", headers=auth(1))).json()
    assert notifications[0]["title"] == "Посещение завершено"


async def test_membership_request_is_approved_with_real_payment_record(
    client: httpx.AsyncClient, db: Engine,
) -> None:
    legacy_purchase = await client.post(
        "/api/v1/me/memberships",
        headers=auth(1), json={"membership_id": 1},
    )
    assert legacy_purchase.status_code == 409
    assert (await client.get("/api/v1/me/memberships", headers=auth(1))).json() == []
    requested = await client.post(
        "/api/v1/me/membership-requests",
        headers=auth(1), json={"membership_id": 1},
    )
    assert requested.status_code == 201
    request_id = requested.json()["request_id"]
    assert requested.json()["status"] == "pending"
    assert (await client.get("/api/v1/me/memberships", headers=auth(1))).json() == []
    assert (await client.get("/api/v1/staff/notifications", headers=auth(4))).json()[0]["category"] == "membership"

    duplicate = await client.post(
        "/api/v1/me/membership-requests",
        headers=auth(1), json={"membership_id": 1},
    )
    assert duplicate.status_code == 409
    approved = await client.post(
        f"/api/v1/staff/membership-requests/{request_id}/approve",
        headers=auth(4), json={"method": "cash", "reference": "Чек 25"},
    )
    assert approved.status_code == 200, approved.text
    card_id = approved.json()["client_membership_id"]
    payments = await client.get("/api/v1/staff/payments", headers=auth(4))
    assert payments.status_code == 200
    assert payments.json()["items"][0]["client_membership_id"] == card_id
    own = (await client.get("/api/v1/me/membership-requests", headers=auth(1))).json()
    assert own[0]["status"] == "approved"
    assert own[0]["client_membership_id"] == card_id
    assert (await client.get("/api/v1/me/notifications", headers=auth(1))).json()[0]["category"] == "membership"


async def test_unpaid_membership_cannot_reserve_a_session(
    client: httpx.AsyncClient, db: Engine,
) -> None:
    with db.begin() as connection:
        today = club_now().date()
        connection.exec_driver_sql("""
            INSERT INTO CLIENT_MEMBERSHIP
                (membership_id, user_id, start_date, end_date, remaining_visits, status)
            VALUES (1, 1, ?, ?, 2, 'active')
        """, (today, today + timedelta(days=9)))
    card_id = (await client.get("/api/v1/me/memberships", headers=auth(1))).json()[0]["client_membership_id"]

    requested = await client.post(
        "/api/v1/me/booking-requests", headers=auth(1),
        json={"session_id": 1, "client_membership_id": card_id},
    )
    assert requested.status_code == 409
    direct = await client.post(
        "/api/v1/me/bookings", headers=auth(1),
        json={"session_id": 1, "client_membership_id": card_id},
    )
    assert direct.status_code == 409


async def test_notification_history_generates_deduplicated_reminders(
    client: httpx.AsyncClient, db: Engine,
) -> None:
    card_id = await buy(client, user=1)
    start_at = club_now() + timedelta(hours=12)
    with db.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE CLIENT_MEMBERSHIP SET end_date=? WHERE client_membership_id=?",
            (club_now().date() + timedelta(days=2), card_id),
        )
        connection.exec_driver_sql(
            "UPDATE CLASS_SESSION SET start_at=? WHERE session_id=1",
            (start_at.replace(tzinfo=None),),
        )
    request = await client.post(
        "/api/v1/me/booking-requests", headers=auth(1),
        json={"session_id": 1, "client_membership_id": card_id},
    )
    booking_id = request.json()["booking_id"]
    await client.post(
        f"/api/v1/staff/booking-requests/{booking_id}/approve", headers=auth(4),
    )

    first = (await client.get("/api/v1/me/notifications", headers=auth(1))).json()
    second = (await client.get("/api/v1/me/notifications", headers=auth(1))).json()
    reminders = [item for item in first if item["category"] == "reminder"]
    assert {item["title"] for item in reminders} == {
        "Предстоящая тренировка", "Скоро истекает абонемент",
    }
    assert {item["notification_id"] for item in reminders} == {
        item["notification_id"] for item in second if item["category"] == "reminder"
    }


async def test_client_cannot_access_another_clients_workflow_or_notifications(
    client: httpx.AsyncClient, db: Engine,
) -> None:
    card_id = await buy(client, user=1)
    request = await client.post(
        "/api/v1/me/booking-requests", headers=auth(1),
        json={"session_id": 1, "client_membership_id": card_id},
    )
    booking_id = request.json()["booking_id"]
    assert (await client.delete(
        f"/api/v1/me/booking-requests/{booking_id}", headers=auth(4),
    )).status_code == 403
    assert (await client.get("/api/v1/me/booking-requests", headers=auth(4))).status_code == 403
