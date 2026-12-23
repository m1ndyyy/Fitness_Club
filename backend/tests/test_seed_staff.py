"""Тесты seed_staff.py: учётные записи администратора и менеджера."""
import sqlite3
from pathlib import Path

import httpx
import pytest
from sqlalchemy import create_engine

from app.core.security import verify_password
from seed_staff import STAFF, seed_staff
from setup_local import initialize_database

SCHEMA_FILE = Path(__file__).resolve().parents[2] / "database" / "schema.sql"

pytestmark = pytest.mark.anyio


def create_database(path: Path) -> None:
    initialize_database(path, SCHEMA_FILE)


def staff_rows(database: Path) -> list[tuple[str, str, str]]:
    with sqlite3.connect(database) as connection:
        return connection.execute(
            "SELECT role, email, password_hash FROM USERS ORDER BY user_id"
        ).fetchall()


def test_seed_staff_creates_missing_accounts(tmp_path: Path) -> None:
    database = tmp_path / "fitness_club.sqlite3"
    create_database(database)

    seed_staff(database)

    rows = staff_rows(database)
    assert [role for role, _, _ in rows] == ["admin", "manager"]
    for (role, email, password_hash), account in zip(rows, STAFF):
        assert email == account["email"]
        assert verify_password(account["password"], password_hash)


def test_seed_staff_updates_existing_accounts(tmp_path: Path) -> None:
    database = tmp_path / "fitness_club.sqlite3"
    create_database(database)
    with sqlite3.connect(database) as connection:
        connection.execute(
            "INSERT INTO USERS (login, full_name, email, password_hash, phone, role, created_at) "
            "VALUES ('old', 'Старый', 'old@club.ru', 'x', '+7 000', 'admin', '2026-01-01')"
        )
        connection.execute(
            "INSERT INTO USERS (login, full_name, email, password_hash, phone, role, created_at) "
            "VALUES ('old2', 'Старый', 'old2@club.ru', 'x', '+7 000', 'manager', '2026-01-01')"
        )

    seed_staff(database)

    rows = staff_rows(database)
    assert len(rows) == 2
    for (role, _, password_hash), account in zip(rows, STAFF):
        assert verify_password(account["password"], password_hash)


def test_seed_staff_is_idempotent(tmp_path: Path) -> None:
    database = tmp_path / "fitness_club.sqlite3"
    create_database(database)

    seed_staff(database)
    seed_staff(database)

    with sqlite3.connect(database) as connection:
        count = connection.execute("SELECT COUNT(*) FROM USERS").fetchone()[0]
    assert count == 2


def test_seed_staff_requires_database(tmp_path: Path) -> None:
    missing = tmp_path / "missing.sqlite3"

    with pytest.raises(SystemExit):
        seed_staff(missing)


async def test_seed_staff_accounts_can_login(
    client: httpx.AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    database = tmp_path / "fitness_club.sqlite3"
    create_database(database)
    seed_staff(database)

    engine = create_engine(f"sqlite:///{database.as_posix()}")
    monkeypatch.setattr("app.api.auth.get_engine", lambda: engine)
    try:
        for account in STAFF:
            response = await client.post(
                "/api/v1/auth/login",
                json={"email": account["email"], "password": account["password"]},
            )
            assert response.status_code == 200
            assert response.json()["token_type"] == "bearer"
    finally:
        engine.dispose()
