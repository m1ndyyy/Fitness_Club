from __future__ import annotations

import os
import sys
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError


def find_env_file(start_directory: Path) -> Path | None:
    for directory in (start_directory, *start_directory.parents):
        candidate = directory / ".env"
        if candidate.is_file():
            return candidate
    return None


def configure_runtime() -> Path | None:
    if getattr(sys, "frozen", False):
        start_directory = Path(sys.executable).resolve().parent
    else:
        start_directory = Path(__file__).resolve().parent

    env_file = find_env_file(start_directory)
    if env_file is not None:
        from dotenv import load_dotenv

        load_dotenv(env_file, override=False)
        os.chdir(env_file.parent)
    elif not os.environ.get("SECRET_KEY") or not os.environ.get("DATABASE_URL"):
        raise RuntimeError(
            "Не найдены настройки подключения. Создайте backend\\.env "
            "по примеру backend\\.env.example."
        )
    return env_file


def verify_database() -> None:
    from app.repositories.users import get_engine

    engine = get_engine()
    if engine is None:
        raise RuntimeError("В backend\\.env не задан DATABASE_URL.")
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except (ImportError, SQLAlchemyError) as error:
        raise RuntimeError(
            "Не удалось подключиться к SQL Server. Проверьте, что SQL Server Express "
            "запущен, а ODBC Driver 18 и backend\\.env настроены."
        ) from error


def show_error(message: str, log_path: Path) -> None:
    import tkinter as tk
    from tkinter import messagebox

    root = tk.Tk()
    root.withdraw()
    messagebox.showerror(
        "Не удалось запустить FORMA",
        f"{message}\n\nПодробности: {log_path}",
        parent=root,
    )
    root.destroy()
