import sqlite3
import subprocess
import sys
import time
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



def ensure_staff_accounts():
    """Устанавливает известные пароли администратора и менеджера при каждом запуске.

    seed_staff.py идемпотентен: обновляет пароль существующим учётным записям
    ролей admin и manager, а при их отсутствии создаёт новые. Это гарантирует
    вход после импорта базы из Excel, где пароли неизвестны.
    """
    run("seed_staff.py", cwd=BACKEND)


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
    ensure_staff_accounts()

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
