from __future__ import annotations

import logging
import sys
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import tkinter as tk
from tkinter import messagebox
from urllib.error import URLError
from urllib.request import urlopen

import webview

from service_config import API_BASE_URL, CLIENT_UI_HOST, CLIENT_UI_PORT, CLIENT_UI_URL

APP_TITLE = "FORMA — фитнес-клуб"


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
    static_directory = bundle_directory / "app" / "static"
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
            width=1360,
            height=880,
            min_size=(980, 680),
            background_color="#111310",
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
