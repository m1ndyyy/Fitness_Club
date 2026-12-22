import sqlite3
import subprocess
import sys
import time
from getpass import getpass
from importlib.util import find_spec
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"
DB = BACKEND / "fitness_club.sqlite3"
HEALTH = "http://127.0.0.1:8765/api/v1/health"
MODULES = ("fastapi", "uvicorn", "sqlalchemy", "pydantic_settings", "jwt", "pwdlib",
           "argon2", "openpyxl", "webview", "keyring")


def run(*args, cwd=ROOT):
    subprocess.run([sys.executable, *args], cwd=cwd, check=True)


def install():
    if all(find_spec(name) for name in MODULES):
        return
    pip = ("-m", "pip", "install", "--default-timeout=120", "--retries", "10")
    run(*pip, "setuptools", "wheel")
    run(*pip, "--no-build-isolation", "-r", "backend/requirements-desktop.txt",
        "-r", "database/requirements-import.txt")


def query(sql):
    db = sqlite3.connect(DB)
    try:
        return db.execute(sql).fetchall()
    finally:
        db.close()



def set_staff_passwords():
    staff = query(
        "SELECT user_id, email, role "
        "FROM USERS "
        "WHERE role IN ('admin', 'manager') "
        "ORDER BY role, user_id"
    )

    if not staff:
        print("Администраторы и менеджеры в базе не найдены.")
        return

    from pwdlib import PasswordHash
    from pwdlib.hashers.argon2 import Argon2Hasher

    hasher = PasswordHash((Argon2Hasher(),))

    for user_id, email, role in staff:
        print(f"\nНастройка входа: {role} — {email}")

        while True:
            password = getpass("Введите новый пароль (от 8 символов): ")

            if len(password) < 8:
                print("Пароль должен содержать минимум 8 символов.")
                continue

            confirmation = getpass("Повторите пароль: ")

            if password != confirmation:
                print("Пароли не совпадают. Попробуйте ещё раз.")
                continue

            break

        password_hash = hasher.hash(password)

        db = sqlite3.connect(DB)
        try:
            with db:
                db.execute(
                    "UPDATE USERS SET password_hash = ? WHERE user_id = ?",
                    (password_hash, user_id)
                )
        finally:
            db.close()

        print(f"Новый пароль установлен: {email}")

    print("\nПароли администратора и менеджера обновлены.")


def server_ready():
    try:
        with urlopen(HEALTH, timeout=2) as response:
            return response.status == 200
    except OSError:
        return False


def main():
    install()
    run("setup_local.py", cwd=BACKEND)
    if not query("SELECT 1 FROM CLASS_SESSION LIMIT 1"):  # импорт только в пустую базу
        run("database/import.py")
    set_staff_passwords()

    server = None
    if not server_ready():
        server = subprocess.Popen([sys.executable, "api_server.py"], cwd=BACKEND)
    try:
        for _ in range(60):
            if server_ready():
                break
            if server and server.poll() is not None:
                raise SystemExit("Сервер не запустился, см. %LOCALAPPDATA%\\FORMA\\api.log")
            time.sleep(1)
        else:
            raise SystemExit("Сервер не ответил за минуту")
        run("client_app.py", cwd=BACKEND)
    finally:
        if server:
            server.terminate()


if __name__ == "__main__":
    main()
