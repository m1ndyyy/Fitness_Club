from collections.abc import AsyncIterator, Iterator
from datetime import datetime, timedelta
from pathlib import Path

import httpx
import pytest

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine

from app.main import app
from app.repositories.attendance import review_table
from app.repositories.bookings import tables


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
async def client() -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as session:
        yield session


@pytest.fixture
def db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Engine]:
    engine = create_engine("sqlite:///" + (tmp_path / "test.db").as_posix())
    with engine.begin() as conn:
        conn.exec_driver_sql("""CREATE TABLE "USERS" (user_id INTEGER PRIMARY KEY, full_name TEXT,
            email TEXT, phone TEXT, role TEXT, created_at DATETIME)""")
        for i, role in enumerate(["Client", "Client", "Admin", "Manager"], 1):
            conn.exec_driver_sql("""INSERT INTO "USERS" VALUES (?, 'Имя', 'a@b.ru', NULL,
                                  ?, '2026-01-01 10:00:00')""", (i, role))
        conn.exec_driver_sql("""CREATE TABLE MEMBERSHIP (membership_id INTEGER PRIMARY KEY,
            duration_days INT, visit_count INT)""")
        conn.exec_driver_sql("INSERT INTO MEMBERSHIP VALUES (1, 10, 2)")
        conn.exec_driver_sql("ALTER TABLE MEMBERSHIP ADD COLUMN price NUMERIC DEFAULT 1200")
        conn.exec_driver_sql("ALTER TABLE MEMBERSHIP ADD COLUMN name TEXT DEFAULT 'Старт'")
        conn.exec_driver_sql("""CREATE TABLE CLIENT_MEMBERSHIP (client_membership_id INTEGER PRIMARY KEY,
            membership_id INT, user_id INT, start_date DATE, end_date DATE, remaining_visits INT, status TEXT)""")
        conn.exec_driver_sql("""CREATE TABLE CLASS_SESSION (session_id INTEGER PRIMARY KEY,
            hall_id INT, start_at DATETIME, title TEXT DEFAULT 'Тренировка')""")
        conn.exec_driver_sql("""CREATE TABLE HALL (
            hall_id INTEGER PRIMARY KEY, name TEXT, capacity INT, description TEXT,
            is_available BOOLEAN NOT NULL DEFAULT 1, unavailable_reason TEXT)""")
        conn.exec_driver_sql("INSERT INTO HALL (hall_id, name, capacity, description) VALUES (1,'А',1,NULL),(3,'Б',3,NULL)")
        for i, days in enumerate([1, 2, -1, 12], 1):
            start = datetime.now() + timedelta(days=days)
            conn.exec_driver_sql("INSERT INTO CLASS_SESSION (session_id, hall_id, start_at) VALUES (?, ?, ?)",
                                 (i, 1 if i == 1 else 3, start.isoformat(" ")))
        conn.exec_driver_sql("""CREATE TABLE BOOKING (booking_id INTEGER PRIMARY KEY, user_id INT,
            session_id INT, client_membership_id INT, booking_date DATETIME, status TEXT,
            attendance TEXT, marked_by INT, UNIQUE(user_id, session_id))""")
        conn.exec_driver_sql("""CREATE TABLE BOOKING_WORKFLOW (
            booking_id INTEGER PRIMARY KEY, status TEXT, reason TEXT,
            original_session_id INT, proposed_session_id INT,
            previous_status TEXT, updated_at DATETIME)""")
        conn.exec_driver_sql("""CREATE TABLE BOOKING_HISTORY (
            event_id INTEGER PRIMARY KEY AUTOINCREMENT, booking_id INT,
            actor_id INT, old_status TEXT, new_status TEXT, details TEXT,
            created_at DATETIME)""")
        conn.exec_driver_sql("""CREATE TABLE MEMBERSHIP_REQUEST (
            request_id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INT,
            membership_id INT, status TEXT, reason TEXT, client_membership_id INT,
            created_at DATETIME, updated_at DATETIME)""")
        conn.exec_driver_sql("""CREATE TABLE NOTIFICATION (
            notification_id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INT,
            category TEXT, title TEXT, message TEXT, booking_id INT,
            membership_request_id INT, created_at DATETIME, read_at DATETIME,
            dedupe_key TEXT)""")
        conn.exec_driver_sql("""CREATE TABLE PAYMENT (
            payment_id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INT,
            client_membership_id INT, amount NUMERIC, payment_date DATETIME,
            method TEXT, status TEXT, reference TEXT)""")
        conn.exec_driver_sql("""CREATE TABLE REVIEW (review_id INTEGER PRIMARY KEY AUTOINCREMENT,
            booking_id INT UNIQUE NOT NULL, rating INT, comment TEXT, created_at DATETIME)""")
    monkeypatch.setattr("app.api.auth.get_engine", lambda: engine)
    monkeypatch.setattr("app.api.routes.bookings.get_engine", lambda: engine)
    yield engine
    review_table.cache_clear()
    tables.cache_clear()
    engine.dispose()
