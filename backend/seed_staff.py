"""Создаёт или обновляет учётные записи администратора и менеджера в локальной базе.

Запуск: backend\\.venv\\Scripts\\python.exe backend\\seed_staff.py
Скрипт устанавливает известные пароли для ролей admin и manager и выводит
данные для входа. Пароли не сохраняются в файлах.
"""
from __future__ import annotations

import sqlite3
from datetime import date
from pathlib import Path

from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher

BACKEND = Path(__file__).resolve().parent
DB = BACKEND / "fitness_club.sqlite3"

STAFF = [
    {
        "role": "admin",
        "login": "admin",
        "full_name": "Администратор FORMA",
        "email": "admin@forma.local",
        "phone": "+7 900 000-00-00",
        "password": "Admin2026!",
    },
    {
        "role": "manager",
        "login": "manager",
        "full_name": "Менеджер FORMA",
        "email": "manager@forma.local",
        "phone": "+7 900 000-00-01",
        "password": "Manager2026!",
    },
]

HASHER = PasswordHash((Argon2Hasher(),))


def seed_staff(database: Path = DB) -> None:
    if not database.exists():
        raise SystemExit(f"База не найдена: {database}. Сначала запустите start.bat")

    connection = sqlite3.connect(database)
    if not connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'USERS'"
    ).fetchone():
        raise SystemExit("В базе нет таблицы USERS. Сначала запустите start.bat")
    try:
        for account in STAFF:
            row = connection.execute(
                "SELECT user_id, email FROM USERS WHERE role = ? ORDER BY user_id LIMIT 1",
                (account["role"],),
            ).fetchone()
            password_hash = HASHER.hash(account["password"])
            if row:
                connection.execute(
                    "UPDATE USERS SET password_hash = ? WHERE user_id = ?",
                    (password_hash, row[0]),
                )
                email = row[1]
                action = "пароль обновлён"
            else:
                connection.execute(
                    "INSERT INTO USERS (login, full_name, email, password_hash, phone, role, created_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (account["login"], account["full_name"], account["email"],
                     password_hash, account["phone"], account["role"], date.today().isoformat()),
                )
                email = account["email"]
                action = "аккаунт создан"
            print(f"{account['role']}: {email} / {account['password']} ({action})")
        connection.commit()
    finally:
        connection.close()


if __name__ == "__main__":
    seed_staff()
