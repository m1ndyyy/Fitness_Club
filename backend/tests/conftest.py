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
        conn.exec_driver_sql("""CREATE TABLE CLIENT_MEMBERSHIP (client_membership_id INTEGER PRIMARY KEY,
            membership_id INT, user_id INT, start_date DATE, end_date DATE, remaining_visits INT, status TEXT)""")
        conn.exec_driver_sql("""CREATE TABLE CLASS_SESSION (session_id INTEGER PRIMARY KEY,
            hall_id INT, start_at DATETIME)""")
        conn.exec_driver_sql("CREATE TABLE HALL (hall_id INTEGER PRIMARY KEY, name TEXT, capacity INT, description TEXT)")
        conn.exec_driver_sql("INSERT INTO HALL VALUES (1,'А',1,NULL),(3,'Б',3,NULL)")
        for i, days in enumerate([1, 2, -1, 12], 1):
            start = datetime.now() + timedelta(days=days)
            conn.exec_driver_sql("INSERT INTO CLASS_SESSION VALUES (?, ?, ?)",
                                 (i, 1 if i == 1 else 3, start.isoformat(" ")))
        conn.exec_driver_sql("""CREATE TABLE BOOKING (booking_id INTEGER PRIMARY KEY, user_id INT,
            session_id INT, client_membership_id INT, booking_date DATETIME, status TEXT,
            attendance TEXT, marked_by INT, UNIQUE(user_id, session_id))""")
        conn.exec_driver_sql("""CREATE TABLE REVIEW (review_id INTEGER PRIMARY KEY AUTOINCREMENT,
            booking_id INT UNIQUE NOT NULL, rating INT, comment TEXT, created_at DATETIME)""")
    monkeypatch.setattr("app.api.auth.get_engine", lambda: engine)
    monkeypatch.setattr("app.api.routes.bookings.get_engine", lambda: engine)
    yield engine
    review_table.cache_clear()
    tables.cache_clear()
    engine.dispose()
