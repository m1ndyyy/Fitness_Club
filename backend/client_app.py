from __future__ import annotations

import json
import logging
import os
import re
import sys
import tempfile
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Protocol
import tkinter as tk
from tkinter import messagebox
from urllib.error import URLError
from urllib.request import urlopen

import webview

from service_config import API_BASE_URL, CLIENT_UI_HOST, CLIENT_UI_PORT, CLIENT_UI_URL

APP_TITLE = "FORMA — фитнес-клуб"
MAX_REMEMBERED_ACCOUNTS = 20
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
CREDENTIAL_SERVICE = "FORMA Fitness Club"


class CredentialBackend(Protocol):
    def get_password(self, service: str, username: str) -> str | None: ...

    def set_password(self, service: str, username: str, password: str) -> None: ...

    def delete_password(self, service: str, username: str) -> None: ...


class QuietStaticHandler(SimpleHTTPRequestHandler):
    def translate_path(self, path: str) -> str:
        if path == "/static":
            path = "/"
        elif path.startswith("/static/"):
            path = path[len("/static"):]
        return super().translate_path(path)

    def log_message(self, format: str, *args: object) -> None:
        logging.getLogger("forma.client").debug(
            "%s - %s",
            self.address_string(),
            format % args,
        )


class LocalStaticServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True


class RememberedAccountStore:
    def __init__(
        self,
        path: Path | None = None,
        credential_backend: CredentialBackend | None = None,
    ) -> None:
        if path is None:
            local_app_data = os.environ.get("LOCALAPPDATA")
            profile_directory = (
                Path(local_app_data)
                if local_app_data
                else Path(__file__).resolve().parent / ".user-data"
            )
            path = profile_directory / "FORMA" / "remembered-accounts.json"
        self.path = path
        self._credential_backend = credential_backend

    def get_accounts(self) -> list[str]:
        if not self.path.exists():
            return []
        try:
            contents = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise RuntimeError("Не удалось прочитать локальный список аккаунтов.") from error
        if not isinstance(contents, list):
            raise RuntimeError("Локальный список аккаунтов имеет неверный формат.")
        accounts: list[str] = []
        seen: set[str] = set()
        for item in contents:
            if not isinstance(item, str) or not EMAIL_PATTERN.fullmatch(item):
                continue
            normalized_email = item.casefold()
            if normalized_email in seen:
                continue
            seen.add(normalized_email)
            accounts.append(item)
            if len(accounts) == MAX_REMEMBERED_ACCOUNTS:
                break
        return accounts

    def get_password(self, email: str) -> str | None:
        normalized_email = self._validate_email(email).casefold()
        backend = self._get_credential_backend()
        from keyring.errors import KeyringError

        try:
            return backend.get_password(CREDENTIAL_SERVICE, normalized_email)
        except KeyringError as error:
            raise RuntimeError(
                "Не удалось получить пароль из защищённого хранилища Windows."
            ) from error

    def remember_account(self, email: str) -> list[str]:
        email = self._validate_email(email)
        accounts = self.get_accounts()
        accounts = [item for item in accounts if item.casefold() != email.casefold()]
        accounts.insert(0, email)
        self._write_accounts(accounts[:MAX_REMEMBERED_ACCOUNTS])
        return accounts[:MAX_REMEMBERED_ACCOUNTS]

    def remember_credentials(self, email: str, password: str) -> list[str]:
        email = self._validate_email(email)
        normalized_email = email.casefold()
        if not password or len(password) > 128:
            raise ValueError("Пароль имеет недопустимую длину.")
        accounts = self.remember_account(email)
        backend = self._get_credential_backend()
        from keyring.errors import KeyringError

        try:
            backend.set_password(CREDENTIAL_SERVICE, normalized_email, password)
        except KeyringError as error:
            raise RuntimeError(
                "Не удалось сохранить пароль в защищённом хранилище Windows."
            ) from error
        return accounts

    def forget_password(self, email: str) -> None:
        normalized_email = self._validate_email(email).casefold()
        backend = self._get_credential_backend()
        from keyring.errors import KeyringError, PasswordDeleteError

        try:
            backend.delete_password(CREDENTIAL_SERVICE, normalized_email)
        except PasswordDeleteError:
            return
        except KeyringError as error:
            raise RuntimeError(
                "Не удалось удалить пароль из защищённого хранилища Windows."
            ) from error

    def remove_account(self, email: str) -> list[str]:
        normalized_email = self._validate_email(email).casefold()
        self.forget_password(normalized_email)
        accounts = [
            item for item in self.get_accounts()
            if item.casefold() != normalized_email
        ]
        self._write_accounts(accounts)
        return accounts

    @staticmethod
    def _validate_email(email: str) -> str:
        normalized_email = email.strip()
        if not EMAIL_PATTERN.fullmatch(normalized_email):
            raise ValueError("Укажите корректный email.")
        return normalized_email

    def _get_credential_backend(self) -> CredentialBackend:
        if self._credential_backend is not None:
            return self._credential_backend
        if sys.platform != "win32":
            raise RuntimeError(
                "Сохранение паролей доступно только в desktop-приложении Windows."
            )
        try:
            import keyring
            from keyring.backends.Windows import WinVaultKeyring

            backend = keyring.get_keyring()
        except ImportError as error:
            raise RuntimeError(
                "Не установлен модуль защищённого хранилища паролей. "
                "Переустановите зависимости desktop-приложения."
            ) from error
        if not isinstance(backend, WinVaultKeyring):
            raise RuntimeError(
                "Windows Credential Manager недоступен. Пароль не был сохранён."
            )
        self._credential_backend = backend
        return backend

    def _write_accounts(self, accounts: list[str]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=self.path.parent,
                prefix=f"{self.path.name}.",
                suffix=".tmp",
                delete=False,
            ) as temporary_file:
                temporary_path = Path(temporary_file.name)
                json.dump(accounts, temporary_file, ensure_ascii=False, indent=2)
                temporary_file.write("\n")
            temporary_path.replace(self.path)
        except OSError as error:
            raise RuntimeError("Не удалось сохранить локальный список аккаунтов.") from error
        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)


def api_is_available() -> bool:
    try:
        with urlopen(f"{API_BASE_URL}/api/v1/health", timeout=2) as response:
            return response.status == 200
    except (OSError, URLError):
        return False


def start_frontend_server(
    port: int = CLIENT_UI_PORT,
) -> tuple[LocalStaticServer, threading.Thread]:
    bundle_directory = Path(
        getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)
    )
    static_directory = (
        bundle_directory / "frontend" if hasattr(sys, "_MEIPASS")
        else bundle_directory.parent / "frontend"
    )
    if not (static_directory / "index.html").is_file():
        raise FileNotFoundError(f"Не найдены файлы интерфейса: {static_directory}")

    handler = partial(QuietStaticHandler, directory=str(static_directory))
    server = LocalStaticServer((CLIENT_UI_HOST, port), handler)
    thread = threading.Thread(
        target=server.serve_forever,
        name="forma-client-ui",
        daemon=True,
    )
    try:
        thread.start()
    except RuntimeError:
        server.server_close()
        raise
    return server, thread


def main() -> int:
    server: LocalStaticServer | None = None
    thread: threading.Thread | None = None
    try:
        server, thread = start_frontend_server()
        webview.create_window(
            APP_TITLE,
            CLIENT_UI_URL,
            maximized=True,
            min_size=(980, 680),
            background_color="#F3F2ED",
            js_api=RememberedAccountStore(),
        )
        webview.start()
        return 0
    except Exception as error:
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror(
            "Не удалось открыть FORMA",
            f"{str(error) or error.__class__.__name__}\n\n"
            "Проверьте, не запущено ли уже клиентское приложение.",
            parent=root,
        )
        root.destroy()
        return 1
    finally:
        if server is not None:
            server.shutdown()
            server.server_close()
        if thread is not None:
            thread.join(timeout=3)


if __name__ == "__main__":
    raise SystemExit(main())
