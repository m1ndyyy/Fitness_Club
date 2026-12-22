import sqlite3
from pathlib import Path

import pytest

import app.repositories.users as users_repository
from setup_local import ensure_local_environment, initialize_database


SCHEMA_FILE = Path(__file__).parents[2] / "database" / "schema.sql"


def test_ensure_local_environment_creates_secure_default_and_is_idempotent(
    tmp_path: Path,
) -> None:
    ensure_local_environment(tmp_path)
    env_file = tmp_path / ".env"
    first_contents = env_file.read_text(encoding="utf-8")

    assert "DATABASE_URL=sqlite:///./fitness_club.sqlite3" in first_contents
    secret_key = next(
        line.removeprefix("SECRET_KEY=")
        for line in first_contents.splitlines()
        if line.startswith("SECRET_KEY=")
    )
    assert len(secret_key) >= 32

    ensure_local_environment(tmp_path)

    assert env_file.read_text(encoding="utf-8") == first_contents


def test_ensure_local_environment_does_not_replace_other_database(
    tmp_path: Path,
) -> None:
    env_file = tmp_path / ".env"
    contents = "DATABASE_URL=postgresql://localhost/fitness\nSECRET_KEY=secret\n"
    env_file.write_text(contents, encoding="utf-8")

    with pytest.raises(RuntimeError, match="использует другую базу"):
        ensure_local_environment(tmp_path)

    assert env_file.read_text(encoding="utf-8") == contents


def test_initialize_database_creates_full_schema_and_is_idempotent(
    tmp_path: Path,
) -> None:
    database_file = tmp_path / "fitness_club.sqlite3"

    initialize_database(database_file, SCHEMA_FILE)
    initialize_database(database_file, SCHEMA_FILE)

    with sqlite3.connect(database_file) as connection:
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
        assert {
            "USERS",
            "MEMBERSHIP",
            "CLIENT_MEMBERSHIP",
            "PAYMENT",
            "SCHEDULE",
            "TRAINER",
            "HALL",
            "CLASS_TYPE",
            "CLASS_SESSION",
            "BOOKING",
            "REVIEW",
            "BOOKING_WORKFLOW",
            "BOOKING_HISTORY",
            "MEMBERSHIP_REQUEST",
            "NOTIFICATION",
        } <= tables


def test_initialize_database_upgrades_existing_workflow_hall_and_notification_tables(
    tmp_path: Path,
) -> None:
    database_file = tmp_path / "existing.sqlite3"
    with sqlite3.connect(database_file) as connection:
        connection.executescript("""
            CREATE TABLE BOOKING_WORKFLOW (
                booking_id INTEGER PRIMARY KEY, status TEXT, updated_at DATETIME
            );
            CREATE TABLE HALL (
                hall_id INTEGER PRIMARY KEY, name TEXT, capacity INTEGER, description TEXT
            );
            CREATE TABLE NOTIFICATION (
                notification_id INTEGER PRIMARY KEY, user_id INTEGER, category TEXT,
                title TEXT, message TEXT, booking_id INTEGER, membership_request_id INTEGER,
                created_at DATETIME, read_at DATETIME
            );
            INSERT INTO HALL (hall_id, name, capacity) VALUES (1, 'Зал А', 12);
        """)

    initialize_database(database_file, SCHEMA_FILE)

    with sqlite3.connect(database_file) as connection:
        columns = {
            table: {row[1] for row in connection.execute(f"PRAGMA table_info({table})")}
            for table in ("BOOKING_WORKFLOW", "HALL", "NOTIFICATION")
        }
        assert "proposed_session_id" in columns["BOOKING_WORKFLOW"]
        assert {"is_available", "unavailable_reason"} <= columns["HALL"]
        assert "dedupe_key" in columns["NOTIFICATION"]
        assert connection.execute("SELECT name FROM HALL WHERE hall_id=1").fetchone() == ("Зал А",)


def test_sqlite_engine_enables_foreign_keys(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    database_url = f"sqlite:///{tmp_path.as_posix()}/fitness_club.sqlite3"
    monkeypatch.setattr(users_repository.settings, "database_url", database_url)
    users_repository.get_engine.cache_clear()
    engine = users_repository.get_engine()
    assert engine is not None
    try:
        with engine.connect() as connection:
            assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
    finally:
        engine.dispose()
        users_repository.get_engine.cache_clear()
