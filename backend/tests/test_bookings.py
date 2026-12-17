import asyncio
from collections.abc import Iterator
from datetime import datetime, timedelta
from pathlib import Path

import httpx
import pytest
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine

from app.core.security import create_access_token
from app.repositories.bookings import tables

pytestmark = pytest.mark.anyio
CARDS = "/api/v1/me/memberships"
BOOK = "/api/v1/me/bookings"


def auth(user: int) -> dict[str, str]:
    return {"Authorization": "Bearer " + create_access_token(str(user))}


@pytest.fixture
def db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Engine]:
    engine = create_engine("sqlite:///" + (tmp_path / "test.db").as_posix())
    with engine.begin() as conn:
        conn.exec_driver_sql("""CREATE TABLE "USER" (user_id INTEGER PRIMARY KEY, name TEXT,
            email TEXT, phone TEXT, role TEXT, created_at DATETIME)""")
        for i, role in enumerate(["Client", "Client", "Admin", "Manager"], 1):
            conn.exec_driver_sql("""INSERT INTO "USER" VALUES (?, 'Имя', 'a@b.ru', NULL,
                                  ?, '2026-01-01 10:00:00')""", (i, role))
        conn.exec_driver_sql("""CREATE TABLE MEMBERSHIP (membership_id INTEGER PRIMARY KEY,
            duration_days INT, visit_count INT)""")
        conn.exec_driver_sql("INSERT INTO MEMBERSHIP VALUES (1, 10, 2)")
        conn.exec_driver_sql("""CREATE TABLE CLIENT_MEMBERSHIP (client_membership_id INTEGER PRIMARY KEY,
            membership_id INT, user_id INT, start_date DATE, end_date DATE, remaining_visits INT, status TEXT)""")
        conn.exec_driver_sql("""CREATE TABLE CLASS_SESSION (session_id INTEGER PRIMARY KEY,
            capacity INT, start_at DATETIME)""")
        for i, days in enumerate([1, 2, -1, 12], 1):
            start = datetime.now() + timedelta(days=days)
            conn.exec_driver_sql("INSERT INTO CLASS_SESSION VALUES (?, ?, ?)",
                                 (i, 1 if i == 1 else 3, start.isoformat(" ")))
        conn.exec_driver_sql("""CREATE TABLE BOOKING (booking_id INTEGER PRIMARY KEY, user_id INT,
            session_id INT, client_membership_id INT, booking_date DATETIME, status TEXT,
            attendance_marked BOOLEAN)""")
    monkeypatch.setattr("app.api.auth.get_engine", lambda: engine)
    monkeypatch.setattr("app.api.routes.bookings.get_engine", lambda: engine)
    yield engine
    tables.cache_clear()
    engine.dispose()


async def buy(client: httpx.AsyncClient, user: int = 1) -> int:
    result = await client.post(CARDS, headers=auth(user), json={"membership_id": 1})
    assert result.status_code == 201
    data = result.json()
    assert data["remaining_visits"] == 2
    assert (datetime.fromisoformat(data["end_date"]) - datetime.fromisoformat(data["start_date"])).days == 9
    return data["client_membership_id"]


async def reserve(client: httpx.AsyncClient, card: int, user: int = 1, session: int = 1) -> httpx.Response:
    return await client.post(BOOK, headers=auth(user),
                             json={"client_membership_id": card, "session_id": session})


async def balance(client: httpx.AsyncClient, user: int = 1) -> int:
    return (await client.get(CARDS, headers=auth(user))).json()[0]["remaining_visits"]


async def test_cycle(client: httpx.AsyncClient, db: Engine) -> None:
    card = await buy(client)
    result = await reserve(client, card, session=2)
    assert result.status_code == 201
    key = result.json()["booking_id"]
    assert (await reserve(client, card, session=2)).status_code == 409
    assert await balance(client) == 1
    assert (await client.get(BOOK, headers=auth(2))).json() == []
    assert (await client.get(CARDS, headers=auth(2))).json() == []
    assert (await reserve(client, card, user=2)).status_code == 404
    url = f"{BOOK}/{key}"
    assert (await client.delete(url, headers=auth(2))).status_code == 404
    results = await asyncio.gather(*(client.delete(url, headers=auth(1)) for _ in range(2)))
    assert [r.status_code for r in results] == [204, 204]
    assert await balance(client) == 2
    assert (await client.get(BOOK, headers=auth(1))).json()[0]["status"] == "cancelled"
    assert (await reserve(client, card, session=2)).status_code == 201


async def test_last_seat(client: httpx.AsyncClient, db: Engine) -> None:
    a, b = await buy(client), await buy(client, 2)
    results = await asyncio.gather(reserve(client, a), reserve(client, b, 2))
    assert sorted(r.status_code for r in results) == [201, 409]
    assert await balance(client) + await balance(client, 2) == 3
    winner = 1 if results[0].status_code == 201 else 2
    assert (await client.delete(BOOK + "/1", headers=auth(winner))).status_code == 204
    assert (await reserve(client, b if winner == 1 else a, 3 - winner)).status_code == 201


@pytest.mark.parametrize("change", ["remaining_visits=0", "status='expired'", "end_date='2000-01-01'"])
async def test_invalid_card(client: httpx.AsyncClient, db: Engine, change: str) -> None:
    card = await buy(client)
    with db.begin() as conn:
        conn.exec_driver_sql("UPDATE CLIENT_MEMBERSHIP SET " + change)
    assert (await reserve(client, card)).status_code == 409


async def test_restrictions(client: httpx.AsyncClient, db: Engine) -> None:
    assert (await client.get(CARDS)).status_code == 401
    for i in [3, 4]:
        assert (await client.post(CARDS, headers=auth(i), json={"membership_id": 1})).status_code == 403
        assert (await client.get(BOOK, headers=auth(i))).status_code == 403
    for body, code in [({"membership_id": 42}, 404), ({"membership_id": 1, "user_id": 2}, 422)]:
        assert (await client.post(CARDS, headers=auth(1), json=body)).status_code == code
    card = await buy(client)
    for session, code in [(3, 409), (4, 409), (99, 404)]:
        assert (await reserve(client, card, session=session)).status_code == code
    assert await balance(client) == 2


async def test_rollback(client: httpx.AsyncClient, db: Engine) -> None:
    card = await buy(client)
    with db.begin() as conn:
        conn.exec_driver_sql("""CREATE TRIGGER reject_insert BEFORE INSERT ON BOOKING
            BEGIN SELECT RAISE(ABORT, 'internal'); END""")
    assert (await reserve(client, card)).status_code == 503
    assert await balance(client) == 2
    assert (await client.get(BOOK, headers=auth(1))).json() == []


@pytest.mark.parametrize("sql", ["UPDATE BOOKING SET attendance_marked=1",
                                 "UPDATE CLASS_SESSION SET start_at='2000-01-01 12:00:00'"])
async def test_no_late_cancel(client: httpx.AsyncClient, db: Engine, sql: str) -> None:
    card = await buy(client)
    assert (await reserve(client, card)).status_code == 201
    with db.begin() as conn:
        conn.exec_driver_sql(sql)
    assert (await client.delete(BOOK + "/1", headers=auth(1))).status_code == 409
    assert await balance(client) == 1


async def test_last_visit(client: httpx.AsyncClient, db: Engine) -> None:
    card = await buy(client)
    with db.begin() as conn:
        conn.exec_driver_sql("UPDATE CLIENT_MEMBERSHIP SET remaining_visits=1")
    results = await asyncio.gather(reserve(client, card), reserve(client, card, session=2))
    assert sorted(r.status_code for r in results) == [201, 409]
    assert await balance(client) == 0
    assert len((await client.get(BOOK, headers=auth(1))).json()) == 1


async def test_cancel_rollback(client: httpx.AsyncClient, db: Engine) -> None:
    card = await buy(client)
    assert (await reserve(client, card)).status_code == 201
    with db.begin() as conn:
        conn.exec_driver_sql("""CREATE TRIGGER reject_update BEFORE UPDATE ON CLIENT_MEMBERSHIP
            BEGIN SELECT RAISE(ABORT, 'internal'); END""")
    assert (await client.delete(BOOK + "/1", headers=auth(1))).status_code == 503
    assert await balance(client) == 1
    assert (await client.get(BOOK, headers=auth(1))).json()[0]["status"] == "booked"
