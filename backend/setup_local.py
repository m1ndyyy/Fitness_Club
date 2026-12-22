from __future__ import annotations

import os
import secrets
import sqlite3
from contextlib import closing
from pathlib import Path


BACKEND_DIR = Path(__file__).resolve().parent
DATABASE_FILE = BACKEND_DIR / "fitness_club.sqlite3"
ENV_FILE = BACKEND_DIR / ".env"
SCHEMA_FILE = BACKEND_DIR.parent / "database" / "schema.sql"
SQLITE_URL = "sqlite:///./fitness_club.sqlite3"


def _read_env_value(contents: str, name: str) -> str | None:
    value = None
    for line in contents.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        key, separator, candidate = line.partition("=")
        if separator and key.strip() == name:
            value = candidate.strip().strip("\"'")
    return value


def ensure_local_environment(backend_dir: Path = BACKEND_DIR) -> None:
    env_file = backend_dir / ".env"
    contents = env_file.read_text(encoding="utf-8") if env_file.exists() else ""
    database_url = _read_env_value(contents, "DATABASE_URL")
    if database_url and database_url != SQLITE_URL:
        raise RuntimeError(
            f"{env_file} использует другую базу. "
            "Сохраните существующие настройки и задайте DATABASE_URL="
            f"{SQLITE_URL} вручную, если хотите переключиться на локальную SQLite."
        )

    process_database_url = os.environ.get("DATABASE_URL")
    if process_database_url and process_database_url != SQLITE_URL:
        raise RuntimeError(
            "В переменной окружения DATABASE_URL задана другая база. "
            f"Удалите её из текущей консоли или задайте {SQLITE_URL}."
        )

    secret_key = _read_env_value(contents, "SECRET_KEY")
    process_secret_key = os.environ.get("SECRET_KEY")
    if secret_key and len(secret_key) < 32:
        raise RuntimeError(f"В {env_file} SECRET_KEY должен содержать не менее 32 символов.")
    if process_secret_key and len(process_secret_key) < 32:
        raise RuntimeError("Переменная окружения SECRET_KEY должна содержать не менее 32 символов.")

    additions: list[str] = []
    if not database_url:
        additions.append(f"DATABASE_URL={SQLITE_URL}")
    if not secret_key and not process_secret_key:
        additions.append(f"SECRET_KEY={secrets.token_urlsafe(48)}")

    if additions:
        if contents and not contents.endswith(("\n", "\r")):
            contents += "\n"
        contents += "\n".join(additions) + "\n"
        env_file.write_text(contents, encoding="utf-8")


def initialize_database(
    database_file: Path = DATABASE_FILE,
    schema_file: Path = SCHEMA_FILE,
) -> None:
    database_file.parent.mkdir(parents=True, exist_ok=True)
    schema = schema_file.read_text(encoding="utf-8")
    with closing(sqlite3.connect(database_file)) as connection:
        with connection:
            connection.execute("PRAGMA foreign_keys = ON")
            migrations = (
                ("BOOKING_WORKFLOW", "proposed_session_id",
                 "INTEGER REFERENCES CLASS_SESSION(session_id)"),
                ("HALL", "is_available", "BOOLEAN NOT NULL DEFAULT 1"),
                ("HALL", "unavailable_reason", "TEXT"),
                ("NOTIFICATION", "dedupe_key", "TEXT"),
            )
            for table, column, definition in migrations:
                exists = connection.execute(
                    "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
                    (table,),
                ).fetchone()
                if exists:
                    columns = {
                        row[1] for row in connection.execute(f"PRAGMA table_info({table})")
                    }
                    if column not in columns:
                        connection.execute(
                            f"ALTER TABLE {table} ADD COLUMN {column} {definition}"
                        )
            connection.executescript(schema)


def main() -> int:
    ensure_local_environment()
    initialize_database()
    print(f"Локальная база SQLite готова: {DATABASE_FILE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
