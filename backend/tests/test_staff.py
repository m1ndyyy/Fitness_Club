from collections.abc import Iterator
from datetime import date, timedelta

import httpx
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine

from app.core.clock import club_now
from app.core.security import create_access_token, hash_password, verify_password
from issue_client_credentials import issue_credentials

pytestmark = pytest.mark.anyio
PASSWORD = "fitness-club-test-password"


@pytest.fixture
def staff_db(tmp_path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Engine]:
    engine = create_engine("sqlite:///" + (tmp_path / "staff.db").as_posix())

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _record) -> None:
        connection.execute("PRAGMA foreign_keys=ON")

    with engine.begin() as connection:
        connection.exec_driver_sql("""
            CREATE TABLE USERS (
                user_id INTEGER PRIMARY KEY AUTOINCREMENT,
                login TEXT NOT NULL UNIQUE,
                full_name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                phone TEXT NOT NULL,
                role TEXT NOT NULL CHECK (role IN ('client','trainer','manager','admin')),
                created_at DATE NOT NULL
            )
        """)
        connection.exec_driver_sql("""
            CREATE TABLE MEMBERSHIP (
                membership_id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                price NUMERIC(10,2) NOT NULL,
                visit_count INTEGER NOT NULL,
                duration_days INTEGER NOT NULL
            )
        """)
        connection.exec_driver_sql("""
            CREATE TABLE CLIENT_MEMBERSHIP (
                client_membership_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES USERS(user_id),
                membership_id INTEGER NOT NULL REFERENCES MEMBERSHIP(membership_id),
                start_date DATE NOT NULL,
                end_date DATE NOT NULL,
                remaining_visits INTEGER NOT NULL,
                status TEXT NOT NULL
            )
        """)
        connection.exec_driver_sql("""
            CREATE TABLE TRAINER (
                trainer_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL UNIQUE REFERENCES USERS(user_id),
                specialization TEXT NOT NULL,
                experience_years INTEGER
            )
        """)
        connection.exec_driver_sql("""
            CREATE TABLE SCHEDULE (
                schedule_id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                created_at DATETIME NOT NULL
            )
        """)
        connection.exec_driver_sql("""
            CREATE TABLE HALL (
                hall_id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                capacity INTEGER NOT NULL,
                description TEXT,
                is_available BOOLEAN NOT NULL DEFAULT 1,
                unavailable_reason TEXT
            )
        """)
        connection.exec_driver_sql("""
            CREATE TABLE CLASS_TYPE (
                type_id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                description TEXT
            )
        """)
        connection.exec_driver_sql("""
            CREATE TABLE CLASS_SESSION (
                session_id INTEGER PRIMARY KEY AUTOINCREMENT,
                schedule_id INTEGER NOT NULL REFERENCES SCHEDULE(schedule_id),
                trainer_id INTEGER NOT NULL REFERENCES TRAINER(trainer_id),
                hall_id INTEGER NOT NULL REFERENCES HALL(hall_id),
                type_id INTEGER NOT NULL REFERENCES CLASS_TYPE(type_id),
                title TEXT NOT NULL,
                description TEXT,
                photo_url TEXT,
                start_at DATETIME NOT NULL,
                duration_min INTEGER NOT NULL
            )
        """)
        connection.exec_driver_sql("""
            CREATE TABLE BOOKING (
                booking_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES USERS(user_id),
                session_id INTEGER NOT NULL REFERENCES CLASS_SESSION(session_id),
                client_membership_id INTEGER NOT NULL REFERENCES CLIENT_MEMBERSHIP(client_membership_id),
                booking_date DATETIME NOT NULL,
                status TEXT NOT NULL,
                attendance TEXT NOT NULL,
                marked_by INTEGER REFERENCES USERS(user_id),
                UNIQUE(user_id, session_id)
            )
        """)
        connection.exec_driver_sql("""
            CREATE TABLE PAYMENT (
                payment_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES USERS(user_id),
                client_membership_id INTEGER NOT NULL REFERENCES CLIENT_MEMBERSHIP(client_membership_id),
                amount NUMERIC(10,2) NOT NULL CHECK(amount >= 0),
                payment_date DATETIME NOT NULL,
                method TEXT NOT NULL CHECK(method IN ('cash','card','transfer')),
                status TEXT NOT NULL CHECK(status IN ('paid','refunded')),
                reference TEXT
            )
        """)
        connection.exec_driver_sql("""
            CREATE TABLE BOOKING_WORKFLOW (
                booking_id INTEGER PRIMARY KEY,
                status TEXT NOT NULL,
                reason TEXT,
                original_session_id INTEGER,
                proposed_session_id INTEGER,
                previous_status TEXT,
                updated_at DATETIME NOT NULL
            )
        """)
        connection.exec_driver_sql("""
            CREATE TABLE BOOKING_HISTORY (
                event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                booking_id INTEGER NOT NULL,
                actor_id INTEGER,
                old_status TEXT,
                new_status TEXT NOT NULL,
                details TEXT,
                created_at DATETIME NOT NULL
            )
        """)
        connection.exec_driver_sql("""
            CREATE TABLE MEMBERSHIP_REQUEST (
                request_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                membership_id INTEGER NOT NULL,
                status TEXT NOT NULL,
                reason TEXT,
                client_membership_id INTEGER,
                created_at DATETIME NOT NULL,
                updated_at DATETIME NOT NULL
            )
        """)
        connection.exec_driver_sql("""
            CREATE TABLE NOTIFICATION (
                notification_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                category TEXT NOT NULL,
                title TEXT NOT NULL,
                message TEXT NOT NULL,
                booking_id INTEGER,
                membership_request_id INTEGER,
                created_at DATETIME NOT NULL,
                read_at DATETIME,
                dedupe_key TEXT UNIQUE
            )
        """)
        for login, name, email, phone, role in [
            ("admin", "Мария Администратор", "admin@club.test", "+70000000001", "admin"),
            ("manager", "Иван Менеджер", "manager@club.test", "+70000000002", "manager"),
            ("client", "Анна Клиент", "client@club.test", "+70000000003", "client"),
        ]:
            connection.exec_driver_sql("""
                INSERT INTO USERS (login, full_name, email, password_hash, phone, role, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (login, name, email, hash_password(PASSWORD), phone, role, date.today()))
        connection.exec_driver_sql("""
            INSERT INTO MEMBERSHIP (name, price, visit_count, duration_days)
            VALUES ('Старт', 1200, 8, 30)
        """)

    monkeypatch.setattr("app.api.auth.get_engine", lambda: engine)
    monkeypatch.setattr("app.api.routes.bookings.get_engine", lambda: engine)
    monkeypatch.setattr("app.api.routes.schedule.get_engine", lambda: engine)
    yield engine
    engine.dispose()


def headers(user_id: int) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(str(user_id))}"}


def test_issued_client_password_is_hashed_and_staff_password_is_unchanged(
    staff_db: Engine,
) -> None:
    credentials = issue_credentials(staff_db)
    assert len(credentials) == 1
    assert credentials[0]["email"] == "client@club.test"

    with staff_db.connect() as connection:
        client_hash = connection.exec_driver_sql(
            "SELECT password_hash FROM USERS WHERE role = 'client'"
        ).scalar_one()
        admin_hash = connection.exec_driver_sql(
            "SELECT password_hash FROM USERS WHERE role = 'admin'"
        ).scalar_one()
    assert verify_password(credentials[0]["password"], client_hash)
    assert verify_password(PASSWORD, admin_hash)


async def test_client_crud_and_role_guard(client: httpx.AsyncClient, staff_db: Engine) -> None:
    listed = await client.get("/api/v1/staff/clients", headers=headers(2))
    assert listed.status_code == 200
    assert listed.json()["total"] == 1
    assert listed.json()["items"][0]["full_name"] == "Анна Клиент"

    created = await client.post("/api/v1/staff/clients", headers=headers(2), json={
        "login": "new-client",
        "full_name": "Новый Клиент",
        "email": "new@club.test",
        "password": PASSWORD,
        "phone": "+70000000004",
        "role": "client",
    })
    assert created.status_code == 201
    client_id = created.json()["user_id"]
    detail = await client.get(f"/api/v1/staff/clients/{client_id}", headers=headers(2))
    assert detail.status_code == 200
    assert detail.json()["profile"]["email"] == "new@club.test"

    updated = await client.patch(f"/api/v1/staff/clients/{client_id}", headers=headers(2), json={
        "full_name": "Клиент Обновлён",
    })
    assert updated.status_code == 200
    assert updated.json()["full_name"] == "Клиент Обновлён"
    denied = await client.get("/api/v1/staff/clients", headers=headers(3))
    assert denied.status_code == 403
    forbidden_delete = await client.delete(f"/api/v1/staff/clients/{client_id}", headers=headers(2))
    assert forbidden_delete.status_code == 403


async def test_public_registration_creates_client_and_signs_in(
    client: httpx.AsyncClient, staff_db: Engine,
) -> None:
    payload = {
        "full_name": "Новый участник",
        "email": " New.Member@Club.Test ",
        "phone": "+7 900 000-00-44",
        "password": "secure-client-passphrase",
    }
    registered = await client.post("/api/v1/auth/register", json=payload)
    assert registered.status_code == 201
    assert registered.headers["cache-control"] == "no-store"
    token = registered.json()["access_token"]
    profile = await client.get(
        "/api/v1/me", headers={"Authorization": f"Bearer {token}"},
    )
    assert profile.status_code == 200
    assert profile.json()["email"] == "new.member@club.test"
    assert profile.json()["role"] == "client"
    assert (await client.get(
        "/api/v1/staff/clients", headers={"Authorization": f"Bearer {token}"},
    )).status_code == 403

    login = await client.post("/api/v1/auth/login", json={
        "email": "NEW.MEMBER@CLUB.TEST",
        "password": payload["password"],
    })
    assert login.status_code == 200
    duplicate = await client.post("/api/v1/auth/register", json={
        **payload, "email": "new.member@club.test",
    })
    assert duplicate.status_code == 409
    elevated = await client.post("/api/v1/auth/register", json={
        **payload, "email": "other@club.test", "role": "admin",
    })
    assert elevated.status_code == 422


async def test_client_detail_reports_expired_membership(
    client: httpx.AsyncClient, staff_db: Engine,
) -> None:
    today = club_now().date()
    with staff_db.begin() as connection:
        connection.exec_driver_sql("""
            INSERT INTO CLIENT_MEMBERSHIP
                (user_id, membership_id, start_date, end_date, remaining_visits, status)
            VALUES (3, 1, ?, ?, 4, 'active')
        """, ((today - timedelta(days=30)).isoformat(), (today - timedelta(days=1)).isoformat()))
    response = await client.get("/api/v1/staff/clients/3", headers=headers(2))
    assert response.status_code == 200
    assert response.json()["memberships"][0]["status"] == "expired"


async def test_trainer_account_is_created_with_profile(
    client: httpx.AsyncClient, staff_db: Engine,
) -> None:
    response = await client.post("/api/v1/admin/users", headers=headers(1), json={
        "login": "trainer-one",
        "full_name": "Ольга Тренер",
        "email": "trainer@club.test",
        "password": PASSWORD,
        "phone": "+70000000005",
        "role": "trainer",
        "specialization": "Йога",
        "experience_years": 6,
    })
    assert response.status_code == 201
    assert response.json()["role"] == "trainer"
    assert response.json()["specialization"] == "Йога"
    login = await client.post("/api/v1/auth/login", json={
        "email": "trainer@club.test", "password": PASSWORD,
    })
    assert login.status_code == 200
    trainer_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    schedule = await client.get("/api/v1/trainer/schedule", headers=trainer_headers)
    assert schedule.status_code == 200
    assert schedule.json() == []
    duplicate = await client.post("/api/v1/admin/users", headers=headers(1), json={
        "login": "trainer-one",
        "full_name": "Дубликат",
        "email": "duplicate@club.test",
        "password": PASSWORD,
        "phone": "+70000000006",
        "role": "client",
    })
    assert duplicate.status_code == 409


async def test_membership_sale_payment_and_dashboard(
    client: httpx.AsyncClient, staff_db: Engine,
) -> None:
    sale = await client.post("/api/v1/staff/clients/3/memberships", headers=headers(2), json={
        "membership_id": 1,
        "method": "card",
    })
    assert sale.status_code == 201
    assert sale.json()["membership"]["remaining_visits"] == 8
    assert sale.json()["payment_id"] == 1

    payments = await client.get("/api/v1/staff/payments", headers=headers(2))
    assert payments.status_code == 200
    assert payments.json()["total"] == 1
    assert payments.json()["total_paid"] == "1200.00"

    now = club_now().replace(tzinfo=None)
    with staff_db.begin() as connection:
        connection.exec_driver_sql("""
            INSERT INTO PAYMENT
                (user_id, client_membership_id, amount, payment_date, method, status)
            VALUES (3, 1, 700, ?, 'cash', 'paid')
        """, (now - timedelta(days=40),))
        connection.exec_driver_sql(
            "INSERT INTO TRAINER (user_id, specialization) VALUES (1, 'Фитнес')"
        )
        connection.exec_driver_sql(
            "INSERT INTO SCHEDULE (name, created_at) VALUES ('Основное', ?)",
            (now,),
        )
        connection.exec_driver_sql(
            "INSERT INTO HALL (name, capacity) VALUES ('Зал 1', 10)"
        )
        connection.exec_driver_sql(
            "INSERT INTO CLASS_TYPE (name) VALUES ('Силовая')"
        )
        connection.exec_driver_sql("""
            INSERT INTO CLASS_SESSION
                (schedule_id, trainer_id, hall_id, type_id, title, start_at, duration_min)
            VALUES (1, 1, 1, 1, 'Тренировка', ?, 60)
        """, (now - timedelta(minutes=5),))
        connection.exec_driver_sql("""
            INSERT INTO BOOKING
                (user_id, session_id, client_membership_id, booking_date,
                 status, attendance, marked_by)
            VALUES (3, 1, 1, ?, 'confirmed', 'attended', 1)
        """, (now,))

    dashboard = await client.get("/api/v1/staff/dashboard", headers=headers(2))
    assert dashboard.status_code == 200
    assert dashboard.json()["clients"] == 1
    assert dashboard.json()["active_clients"] == 1
    assert dashboard.json()["active_memberships"] == 1
    assert dashboard.json()["revenue"] == "1900.00"
    assert dashboard.json()["revenue_month"] == "1200.00"
    assert dashboard.json()["visits_today"] == 1
    assert len(dashboard.json()["attendance"]) == 14
    assert len(dashboard.json()["revenue_trend"]) == 6

    denied = await client.get("/api/v1/staff/payments", headers=headers(3))
    assert denied.status_code == 403


async def test_self_profile_and_password_change(client: httpx.AsyncClient, staff_db: Engine) -> None:
    updated = await client.patch("/api/v1/me", headers=headers(3), json={
        "full_name": "Анна Новая",
        "email": "anna-new@club.test",
        "phone": "+70000000009",
    })
    assert updated.status_code == 200
    assert updated.json()["name"] == "Анна Новая"

    invalid = await client.patch("/api/v1/me", headers=headers(3), json={
        "current_password": "wrong-password",
        "new_password": "new-fitness-password",
    })
    assert invalid.status_code == 400
    changed = await client.patch("/api/v1/me", headers=headers(3), json={
        "current_password": PASSWORD,
        "new_password": "new-fitness-password",
    })
    assert changed.status_code == 200
    old_login = await client.post("/api/v1/auth/login", json={
        "email": "anna-new@club.test", "password": PASSWORD,
    })
    new_login = await client.post("/api/v1/auth/login", json={
        "email": "anna-new@club.test", "password": "new-fitness-password",
    })
    assert old_login.status_code == 401
    assert new_login.status_code == 200
