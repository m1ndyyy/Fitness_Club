"""Проверка API на локальной копии базы команды с откатом тестовых строк."""
from contextlib import contextmanager, nullcontext
from datetime import timedelta
import secrets

import httpx
import pytest
from sqlalchemy import text

from app.core.clock import club_now
from app.core.security import hash_password
from app.repositories.users import get_engine
from app.repositories.bookings import tables
from app.repositories.attendance import review_table
from app.repositories.admin import table


@pytest.mark.anyio
async def test_localdb(client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch) -> None:
    engine = get_engine()
    if engine is None or engine.dialect.name != "mssql":
        pytest.skip("Не задана тестовая база SQL Server")
    with engine.connect() as conn:
        database = conn.exec_driver_sql("SELECT DB_NAME()").scalar_one()
        if not database.startswith("FitnessClub_Test_"):
            pytest.skip("Требуется отдельная база FitnessClub_Test_*")
        conn.rollback()

        tables(engine)
        review_table(engine)
        for name in ("CLASS_SESSION", "TRAINER", "HALL", "SCHEDULE", "CLASS_TYPE", "BOOKING"):
            table(engine, name)

        @contextmanager
        def unit():
            with conn.begin_nested():
                yield conn

        # Все последовательные запросы используют одно соединение с внешней транзакцией.
        with monkeypatch.context() as patch:
            patch.setattr(engine, "connect", lambda: nullcontext(conn))
            patch.setattr(engine, "begin", unit)
            try:
                await exercise(client, conn)
            finally:
                conn.rollback()


async def exercise(client, conn) -> None:
    prefix = "/api/v1"
    auth = {}
    ids = {}
    password = secrets.token_urlsafe(32)
    for role in ("client", "manager", "admin"):
        identity = secrets.token_hex(10)
        email = identity + "@example.test"
        ids[role] = conn.execute(text("""
            INSERT INTO USERS (login, full_name, email, password_hash, phone, role, created_at)
            OUTPUT inserted.user_id VALUES (:login, 'Test', :email, :pwd, '000', :role, GETDATE())
        """), dict(login=identity, email=email, pwd=hash_password(password), role=role)).scalar_one()
        login = await client.post(prefix + "/auth/login", json={"email": email, "password": password})
        assert login.status_code == 200
        auth[role] = {"Authorization": "Bearer " + login.json()["access_token"]}
        me = await client.get(prefix + "/me", headers=auth[role])
        assert me.json()["role"] == role

    async def request(method, path, status=200, role="client", data=None):
        response = await client.request(method, prefix + path, headers=auth[role], json=data)
        assert response.status_code == status, (path, response.status_code, response.text[:120])
        return response.json() if status != 204 else None

    for path in ("trainers", "memberships", "class-types", "halls"):
        assert await request("GET", "/" + path)
    assert (await request("GET", "/sessions"))["total"] > 0
    plan = (await request("GET", "/memberships"))[0]
    card = await request("POST", "/me/memberships", 201, data={"membership_id": plan["membership_id"]})
    session = dict(conn.exec_driver_sql("""
        SELECT TOP 1 schedule_id, trainer_id, hall_id, type_id FROM CLASS_SESSION
    """).mappings().one())
    # Ищем свободный получасовой интервал, даже если деморасписание уже загружено.
    start = club_now() + timedelta(hours=1)
    for _ in range(48):
        busy = conn.execute(text("""
            SELECT COUNT(*) FROM CLASS_SESSION
            WHERE (trainer_id=:trainer_id OR hall_id=:hall_id)
              AND start_at<:finish AND DATEADD(minute, duration_min, start_at)>:start
        """), session | {"start": start, "finish": start + timedelta(minutes=30)}).scalar_one()
        if not busy:
            break
        start += timedelta(minutes=30)
    else:
        pytest.fail("Нет свободного интервала для проверки записи")
    session.update(title="SQL integration", duration_min=30, start_at=start.isoformat())
    created = await request("POST", "/admin/sessions", 201, "admin", session)
    sid = created["session_id"]
    path = f"/sessions/{sid}"
    free = (await request("GET", path))["free_seats"]
    body = {"session_id": sid, "client_membership_id": card["client_membership_id"]}
    booking = await request("POST", "/me/bookings", 201, data=body)
    key = booking["booking_id"]
    assert (await request("GET", path))["free_seats"] == free - 1
    await request("DELETE", f"/me/bookings/{key}", 204)
    assert (await request("GET", path))["free_seats"] == free
    assert (await request("POST", "/me/bookings", 201, data=body))["booking_id"] == key
    conn.execute(text("UPDATE CLASS_SESSION SET start_at=:start WHERE session_id=:id"),
                 {"id": sid, "start": club_now() - timedelta(hours=1)})
    marked = await request("PUT", f"/bookings/{key}/attendance", role="manager")
    assert marked["marked_by"] == ids["manager"]
    review = await request("POST", f"/me/bookings/{key}/reviews", 201, data={"rating": 5})
    await request("DELETE", f"/me/reviews/{review['review_id']}", 204)
    await request("POST", "/auth/logout", 204)
    await request("GET", "/me", 401)
