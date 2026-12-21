import asyncio
from datetime import datetime, timedelta

import httpx
import pytest
from sqlalchemy.engine import Engine

from tests.booking_helpers import auth, balance, buy

pytestmark = pytest.mark.anyio
ROOT = "/api/v1/admin/"
ADMIN = auth(3)
DATA = {
    "schedules": ("schedule_id", {"name": "Лето"}),
    "trainers": ("trainer_id", {"user_id": 2, "specialization": "Йога"}),
    "halls": ("hall_id", {"name": "Зал", "capacity": 5}),
    "class-types": ("type_id", {"name": "Йога"}),
    "memberships": ("membership_id", {"name": "Тариф", "price": "1200.50",
                                       "visit_count": 8, "duration_days": 30}),
}


@pytest.fixture
def schema(db: Engine, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.api.routes.schedule.get_engine", lambda: db)
    with db.begin() as conn:
        for sql in (
            "CREATE TABLE SCHEDULE (schedule_id INTEGER PRIMARY KEY, name TEXT, created_at DATETIME)",
            "CREATE TABLE TRAINER (trainer_id INTEGER PRIMARY KEY, user_id INT, specialization TEXT, experience_years INT)",
            "DELETE FROM HALL",
            "CREATE TABLE CLASS_TYPE (type_id INTEGER PRIMARY KEY, name TEXT, description TEXT)",
            "DELETE FROM CLASS_SESSION",
        ):
            conn.exec_driver_sql(sql)
        for table_name, column_name, definition in [
            ("MEMBERSHIP", "name", "TEXT DEFAULT 'Базовый'"),
            ("MEMBERSHIP", "price", "DECIMAL(10,2) DEFAULT 100"),
            ("CLASS_SESSION", "trainer_id", "INT"),
            ("CLASS_SESSION", "description", "TEXT"),
            ("CLASS_SESSION", "photo_url", "TEXT"),
            ("CLASS_SESSION", "type_id", "INT"),
            ("CLASS_SESSION", "schedule_id", "INT"),
            ("CLASS_SESSION", "duration_min", "INT"),
            ("CLASS_SESSION", "title", "TEXT"),
        ]:
            columns = {
                row[1] for row in conn.exec_driver_sql(f"PRAGMA table_info({table_name})")
            }
            if column_name not in columns:
                conn.exec_driver_sql(
                    f"ALTER TABLE {table_name} ADD COLUMN {column_name} {definition}"
                )


@pytest.fixture
async def session(client: httpx.AsyncClient, schema: None) -> dict:
    item = {"title": "Баланс", "duration_min": 60,
            "start_at": (datetime.now() + timedelta(days=2)).isoformat()}
    for path, (key, data) in DATA.items():
        if path != "memberships":
            response = await client.post(ROOT + path, json=data, headers=ADMIN)
            assert response.status_code == 201, response.text
            item[key] = response.json()[key]
    return item


@pytest.mark.parametrize("path", DATA)
async def test_crud(client: httpx.AsyncClient, schema: None, path: str) -> None:
    key, data = DATA[path]
    url = ROOT + path
    created = await client.post(url, json=data, headers=ADMIN)
    assert created.status_code == 201
    card = url + "/" + str(created.json()[key])
    assert (await client.get(card, headers=ADMIN)).json() == created.json()
    assert created.json() in (await client.get(url, headers=ADMIN)).json()
    field = "specialization" if path == "trainers" else "name"
    changed = await client.patch(card, json={field: "Новое"}, headers=ADMIN)
    assert changed.json()[field] == "Новое"
    for invalid in [{}, {field: "  "}, {"unknown": 42}]:
        assert (await client.patch(card, json=invalid, headers=ADMIN)).status_code == 422
    assert (await client.delete(card, headers=ADMIN)).status_code == 204
    assert (await client.get(card, headers=ADMIN)).status_code == 404


async def test_conflicts(client: httpx.AsyncClient, session: dict) -> None:
    url = ROOT + "sessions"
    for delta, status in [({"capacity": 11}, 422), ({"trainer_id": 90}, 404),
                          ({"start_at": "2000-01-01T10:00:00"}, 409), ({"duration_min": 0}, 422)]:
        assert (await client.post(url, json=session | delta, headers=ADMIN)).status_code == status
    results = await asyncio.gather(*(client.post(url, json=session, headers=ADMIN) for _ in range(2)))
    assert sorted(r.status_code for r in results) == [201, 409]
    for path in ["halls", "trainers", "schedules", "class-types"]:
        assert (await client.delete(ROOT + path + "/1", headers=ADMIN)).status_code == 409
    assert (await client.patch(ROOT + "halls/1", json={"capacity": 3}, headers=ADMIN)).status_code == 200
    for path, data, field in [("trainers", {"user_id": 1, "specialization": "Бокс"}, "trainer_id"),
                              ("halls", {"name": "Б", "capacity": 8}, "hall_id")]:
        result = await client.post(ROOT + path, json=data, headers=ADMIN)
        assert result.status_code == 201
        assert (await client.post(url, json=session | {field: 2}, headers=ADMIN)).status_code == 409
    adjacent = datetime.fromisoformat(session["start_at"]) + timedelta(hours=1)
    result = await client.post(url, json=session | {"start_at": adjacent.isoformat()}, headers=ADMIN)
    assert result.status_code == 201
    assert (await client.patch(url + "/1", json={"duration_min": 61}, headers=ADMIN)).status_code == 409
    assert (await client.patch(url + "/1", json={"duration_min": 59}, headers=ADMIN)).status_code == 200
    assert (await client.delete(url + "/1", headers=ADMIN)).status_code == 204


async def test_admin_reservation(client: httpx.AsyncClient, session: dict) -> None:
    url = ROOT + "bookings"
    assert (await client.post(ROOT + "sessions", json=session, headers=ADMIN)).status_code == 201
    card = await buy(client)
    data = {"user_id": 1, "session_id": 1, "client_membership_id": card}
    for owner, expected in [(2, 404), (3, 409), (1, 201), (1, 409)]:
        result = await client.post(url, json=data | {"user_id": owner}, headers=ADMIN)
        assert result.status_code == expected
    public = await client.get("/api/v1/sessions/1")
    assert public.json()["free_seats"] == 4
    assert public.json()["class_type"] == "Йога"
    assert await balance(client) == 1
    assert (await client.get(url + "?client_id=2", headers=ADMIN)).json() == []
    assert len((await client.get(url + "?session_id=1", headers=ADMIN)).json()) == 1
    for resource in ["sessions/1", "memberships/1"]:
        assert (await client.delete(ROOT + resource, headers=ADMIN)).status_code == 409
    assert (await client.patch(url + "/1", json={"status": "visited"}, headers=ADMIN)).status_code == 422
    for _ in range(2):
        result = await client.patch(url + "/1", json={"status": "cancelled"}, headers=ADMIN)
        assert result.json()["status"] == "cancelled"
    assert await balance(client) == 2
    day = session["start_at"][:10]
    listing = await client.get("/api/v1/sessions", params={"date": day, "trainer_id": 1})
    assert listing.json()["items"][0]["free_seats"] == 5


async def test_closing_hall_blocks_booking_and_notifies_reserved_clients(
    client: httpx.AsyncClient, session: dict,
) -> None:
    membership = await client.post(ROOT + "memberships", json={
        "name": "Старт", "price": "1200.00", "visit_count": 8, "duration_days": 30,
    }, headers=ADMIN)
    assert membership.status_code == 201
    created_session = await client.post(ROOT + "sessions", json=session, headers=ADMIN)
    assert created_session.status_code == 201
    session_id = created_session.json()["session_id"]
    card_id = await buy(client)
    request = await client.post(
        "/api/v1/me/booking-requests", headers=auth(1),
        json={"session_id": session_id, "client_membership_id": card_id},
    )
    assert request.status_code == 201

    closed = await client.patch(
        ROOT + "halls/1",
        headers=ADMIN,
        json={"is_available": False, "unavailable_reason": "Плановое обслуживание"},
    )
    assert closed.status_code == 200
    assert closed.json()["is_available"] is False
    schedule = await client.get(f"/api/v1/sessions/{session_id}")
    assert schedule.json()["hall_available"] is False
    assert schedule.json()["free_seats"] == 0

    another_card = await buy(client, user=2)
    rejected = await client.post(
        "/api/v1/me/booking-requests", headers=auth(2),
        json={"session_id": session_id, "client_membership_id": another_card},
    )
    assert rejected.status_code == 409
    notifications = (await client.get("/api/v1/notifications", headers=auth(1))).json()
    assert any(
        item["category"] == "schedule"
        and "Плановое обслуживание" in item["message"]
        for item in notifications
    )


@pytest.mark.parametrize("user", [None, 1, 4])
async def test_admin_only(client: httpx.AsyncClient, db: Engine, user: int | None) -> None:
    headers = auth(user) if user else {}
    for path in [*DATA, "sessions", "bookings"]:
        for method in ["GET", "POST", "PATCH", "DELETE"]:
            if path == "bookings" and method == "DELETE":
                continue
            url = ROOT + path + ("/1" if method in {"PATCH", "DELETE"} else "")
            result = await client.request(method, url, headers=headers)
            assert result.status_code == (403 if user else 401)


async def test_admin_docs(client: httpx.AsyncClient) -> None:
    paths = (await client.get("/openapi.json")).json()["paths"]
    operations = [op for path, methods in paths.items() if path.startswith(ROOT)
                  for op in methods.values()]
    assert len(operations) == 38
    assert all(op["security"] == [{"HTTPBearer": []}] for op in operations)


async def test_invalid_changes(client: httpx.AsyncClient, session: dict) -> None:
    for path, changes in [
        ("halls", {"capacity": None}), ("halls", {"capacity": 0}),
        ("memberships", {"price": -1}), ("memberships", {"price": "0.001"}),
        ("trainers", {"role": "admin"}), ("schedules", {"created_at": "2020-01-01"}),
    ]:
        result = await client.patch(ROOT + path + "/1", json=changes, headers=ADMIN)
        assert result.status_code == 422
    duplicate = await client.post(ROOT + "trainers", json={"user_id": 2, "specialization": "Бокс"}, headers=ADMIN)
    assert duplicate.status_code == 409
    missing = await client.post(ROOT + "trainers", json={"user_id": 999, "specialization": "Бокс"}, headers=ADMIN)
    assert missing.status_code == 404


async def test_dates_and_legacy_rows(client: httpx.AsyncClient, session: dict, db: Engine) -> None:
    url = ROOT + "sessions"
    bad = {"start_at": "9999-12-30T12:00:00"}
    assert (await client.post(url, json=session | bad, headers=ADMIN)).status_code == 422
    assert (await client.post(url, json=session, headers=ADMIN)).status_code == 201
    assert (await client.patch(url + "/1", json=bad, headers=ADMIN)).status_code == 422
    with db.begin() as conn:
        conn.exec_driver_sql("UPDATE CLASS_SESSION SET start_at='9999-12-30 12:00:00'")
    result = await client.get("/api/v1/sessions")
    assert result.status_code == 200
    assert result.json()["items"][0]["starts_at"].startswith("9999-12-30T12:00:00")


async def test_booked_session_full_patch(client: httpx.AsyncClient, session: dict) -> None:
    url = ROOT + "sessions"
    assert (await client.post(url, json=session, headers=ADMIN)).status_code == 201
    card = await buy(client)
    data = {"user_id": 1, "session_id": 1, "client_membership_id": card}
    assert (await client.post(ROOT + "bookings", json=data, headers=ADMIN)).status_code == 201
    edited = session | {"title": "Новое название", "description": "Новое описание"}
    result = await client.patch(url + "/1", json=edited, headers=ADMIN)
    assert result.status_code == 200
    assert result.json()["title"] == edited["title"]
    forbidden = edited | {"duration_min": 30}
    assert (await client.patch(url + "/1", json=forbidden, headers=ADMIN)).status_code == 409


async def test_club_offset(client: httpx.AsyncClient, session: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    from app.core.config import settings

    monkeypatch.setattr(settings, "club_utc_offset_minutes", 330)
    result = await client.post(ROOT + "sessions", json=session, headers=ADMIN)
    assert result.status_code == 201
    public = await client.get("/api/v1/sessions/1")
    assert public.json()["starts_at"] == session["start_at"] + "+05:30"


async def test_hall_capacity(client: httpx.AsyncClient, session: dict) -> None:
    assert (await client.post(ROOT + "sessions", json=session, headers=ADMIN)).status_code == 201
    for owner in (1, 2):
        card = await buy(client, owner)
        data = {"user_id": owner, "session_id": 1, "client_membership_id": card}
        assert (await client.post(ROOT + "bookings", json=data, headers=ADMIN)).status_code == 201
    result = await client.patch(ROOT + "halls/1", json={"capacity": 1}, headers=ADMIN)
    assert result.status_code == 409
    assert (await client.get("/api/v1/sessions/1")).json()["free_seats"] == 3
