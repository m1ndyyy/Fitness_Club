from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import time
import tkinter as tk
from pathlib import Path
from tkinter import messagebox
from urllib.error import URLError
from urllib.request import urlopen

from service_config import API_BASE_URL

DATABASE_SERVICE_NAME = os.environ.get(
    "FORMA_SQL_SERVER_SERVICE",
    "MSSQL$SQLEXPRESS",
)
SERVICE_POLL_MILLISECONDS = 1500
API_POLL_MILLISECONDS = 750
API_START_TIMEOUT_SECONDS = 40
SERVICE_STATE_PATTERN = re.compile(
    r":\s*\d+\s+(RUNNING|STOPPED|START_PENDING|STOP_PENDING|PAUSED|"
    r"CONTINUE_PENDING|PAUSE_PENDING)\b"
)
SERVICE_ERROR_PATTERN = re.compile(r"(?:FAILED|error)\s+(\d+)", re.IGNORECASE)


class ServiceControlError(RuntimeError):
    pass


def _run_service_command(*arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["sc.exe", *arguments],
        capture_output=True,
        text=True,
        encoding="mbcs",
        errors="replace",
        timeout=10,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        check=False,
    )


def query_service_state(service_name: str = DATABASE_SERVICE_NAME) -> str:
    if sys.platform != "win32":
        raise ServiceControlError("Управление SQL Server доступно только в Windows.")

    result = _run_service_command("query", service_name)
    output = result.stdout + result.stderr
    if "1060" in output:
        return "NOT_INSTALLED"
    if result.returncode:
        raise ServiceControlError("Не удалось получить состояние службы SQL Server.")

    match = SERVICE_STATE_PATTERN.search(output)
    if match is None:
        raise ServiceControlError("Служба SQL Server вернула неизвестное состояние.")
    return match.group(1)


def set_service_state(action: str, service_name: str = DATABASE_SERVICE_NAME) -> None:
    if action not in {"start", "stop"}:
        raise ValueError("Service action must be 'start' or 'stop'.")
    if sys.platform != "win32":
        raise ServiceControlError("Управление SQL Server доступно только в Windows.")

    state = query_service_state(service_name)
    expected_state = "RUNNING" if action == "start" else "STOPPED"
    if state == expected_state:
        return
    if state == "NOT_INSTALLED":
        raise ServiceControlError(
            f"Служба SQL Server «{service_name}» не найдена."
        )

    result = _run_service_command(action, service_name)
    if result.returncode == 0:
        return

    output = result.stdout + result.stderr
    error_match = SERVICE_ERROR_PATTERN.search(output)
    error_code = int(error_match.group(1)) if error_match else result.returncode
    if error_code == 5:
        raise ServiceControlError(
            "Недостаточно прав для управления SQL Server. "
            "Запустите FORMA Server Control от имени администратора."
        )
    if error_code in {1056, 1062}:
        return
    raise ServiceControlError(
        f"Не удалось выполнить команду службы SQL Server (код {error_code})."
    )


def locate_application(
    controller_file: Path,
    executable_file: Path,
    frozen: bool,
) -> Path:
    distribution_directory = (
        executable_file.resolve().parent.parent
        if frozen
        else controller_file.resolve().parent / "dist"
    )
    return distribution_directory / "FORMA-Desktop" / "FORMA-Desktop.exe"


def locate_api_server(
    controller_file: Path,
    executable_file: Path,
    frozen: bool,
) -> Path:
    distribution_directory = (
        executable_file.resolve().parent.parent
        if frozen
        else controller_file.resolve().parent / "dist"
    )
    return distribution_directory / "FORMA-API" / "FORMA-API.exe"


def api_is_available(timeout: float = 0.5) -> bool:
    try:
        with urlopen(f"{API_BASE_URL}/api/v1/health", timeout=timeout) as response:
            return response.status == 200
    except (OSError, URLError):
        return False


class ServerControl:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title("FORMA — управление сервисами")
        self.root.geometry("650x390")
        self.root.resizable(False, False)
        self.root.configure(bg="#111310")
        self.root.protocol("WM_DELETE_WINDOW", self.close_controller)

        self.api_process: subprocess.Popen[bytes] | None = None
        self.database_service_name = DATABASE_SERVICE_NAME
        self.database_state = "UNKNOWN"
        self.api_state = "STOPPED"
        self.api_start_requested = False
        self.start_all_requested = False
        self.stop_all_requested = False
        self.close_after_stop = False
        self.api_deadline = 0.0
        self.start_all_deadline = 0.0
        self.status = tk.StringVar(value="API: остановлено")
        self.database_status = tk.StringVar(value="База данных: проверка…")

        tk.Label(
            self.root,
            text="FORMA",
            bg="#111310",
            fg="#c6f36b",
            font=("Segoe UI", 22, "bold"),
        ).pack(pady=(20, 2))
        tk.Label(
            self.root,
            text="ЦЕНТР УПРАВЛЕНИЯ БАЗОЙ ДАННЫХ И API",
            bg="#111310",
            fg="#9da397",
            font=("Segoe UI", 9),
        ).pack(pady=(0, 18))

        all_actions = tk.Frame(self.root, bg="#111310")
        all_actions.pack(pady=(0, 14))
        self.start_all_button = tk.Button(
            all_actions,
            text="Запустить БД и API",
            command=self.start_all,
            width=24,
            height=2,
            bg="#c6f36b",
            fg="#171914",
            activebackground="#d3ff7e",
            relief=tk.FLAT,
            font=("Segoe UI", 10, "bold"),
            cursor="hand2",
        )
        self.start_all_button.pack(side=tk.LEFT, padx=6)
        self.stop_all_button = tk.Button(
            all_actions,
            text="Остановить API и БД",
            command=self.stop_all,
            width=24,
            height=2,
            bg="#242820",
            fg="#f0f2ec",
            activebackground="#30372a",
            disabledforeground="#687063",
            relief=tk.FLAT,
            font=("Segoe UI", 10, "bold"),
            cursor="hand2",
            state=tk.DISABLED,
        )
        self.stop_all_button.pack(side=tk.LEFT, padx=6)

        services = tk.Frame(self.root, bg="#111310")
        services.pack(fill=tk.BOTH, expand=True, padx=32)

        database_card = tk.Frame(
            services,
            bg="#1a1d17",
            highlightbackground="#30352c",
            highlightthickness=1,
        )
        database_card.pack(fill=tk.X, pady=(0, 12))
        tk.Label(
            database_card,
            text="СЛУЖБА SQL SERVER · БАЗА ДАННЫХ",
            bg="#1a1d17",
            fg="#9da397",
            font=("Segoe UI", 9, "bold"),
        ).pack(anchor=tk.W, padx=16, pady=(13, 3))
        tk.Label(
            database_card,
            textvariable=self.database_status,
            bg="#1a1d17",
            fg="#f0f2ec",
            font=("Segoe UI", 11),
        ).pack(anchor=tk.W, padx=16, pady=(4, 14))

        api_card = tk.Frame(
            services,
            bg="#1a1d17",
            highlightbackground="#30352c",
            highlightthickness=1,
        )
        api_card.pack(fill=tk.X)
        tk.Label(
            api_card,
            text="API · СЛУЖЕБНЫЙ ПРОЦЕСС",
            bg="#1a1d17",
            fg="#9da397",
            font=("Segoe UI", 9, "bold"),
        ).pack(anchor=tk.W, padx=16, pady=(13, 3))
        tk.Label(
            api_card,
            textvariable=self.status,
            bg="#1a1d17",
            fg="#f0f2ec",
            font=("Segoe UI", 11),
        ).pack(anchor=tk.W, padx=16, pady=(4, 14))

        tk.Label(
            self.root,
            text="«Запустить всё» включает базу и API одним нажатием. "
            "После этого откройте отдельное приложение FORMA Fitness Club.",
            bg="#111310",
            fg="#9da397",
            font=("Segoe UI", 9),
            wraplength=570,
            justify=tk.CENTER,
        ).pack(side=tk.BOTTOM, pady=15)
        self.root.after(100, self.refresh_database_status)
        self.root.after(200, self.refresh_api_status)

    def control_database(self, action: str) -> None:
        if action == "stop" and self.api_is_running():
            messagebox.showwarning(
                "Сначала остановите API",
                "Остановите API, прежде чем выключать SQL Server.",
                parent=self.root,
            )
            return
        try:
            set_service_state(action, self.database_service_name)
        except (OSError, ServiceControlError, subprocess.TimeoutExpired) as error:
            if action == "start":
                self.start_all_requested = False
            messagebox.showerror(
                "Не удалось управлять базой данных",
                str(error),
                parent=self.root,
            )
        self.update_database_status()

    def start_all(self) -> None:
        try:
            self.database_state = query_service_state(self.database_service_name)
        except (OSError, ServiceControlError, subprocess.TimeoutExpired) as error:
            messagebox.showerror(
                "Не удалось проверить базу данных",
                str(error),
                parent=self.root,
            )
            self.update_database_status()
            return

        self.update_database_status()
        if self.database_state == "RUNNING":
            self.start_api()
        elif self.database_state == "STOPPED":
            self.start_all_requested = True
            self.start_all_deadline = time.monotonic() + 90
            self.control_database("start")
        else:
            messagebox.showwarning(
                "База данных недоступна",
                "Дождитесь остановки/запуска SQL Server и попробуйте снова.",
                parent=self.root,
            )

    def stop_all(self) -> None:
        if self.api_process is not None and self.api_process.poll() is None:
            self.stop_all_requested = True
            self.stop_api()
            return
        if api_is_available():
            messagebox.showwarning(
                "API запущено отдельно",
                "Остановите API через то приложение, которое его запустило, "
                "затем выключите SQL Server.",
                parent=self.root,
            )
            return
        self.control_database("stop")

    def update_database_status(self) -> None:
        try:
            self.database_state = query_service_state(self.database_service_name)
        except (OSError, ServiceControlError, subprocess.TimeoutExpired) as error:
            self.database_state = "ERROR"
            self.database_status.set(f"База данных: ошибка проверки — {error}")
        else:
            status_text = {
                "RUNNING": "SQL Server запущен",
                "STOPPED": "SQL Server остановлен",
                "START_PENDING": "Запускается SQL Server…",
                "STOP_PENDING": "Останавливается SQL Server…",
                "NOT_INSTALLED": (
                    f"Служба SQL Server «{self.database_service_name}» не найдена"
                ),
            }
            self.database_status.set(
                status_text.get(self.database_state, "База данных: неизвестное состояние")
            )
        self.update_control_states()

    def refresh_database_status(self) -> None:
        self.update_database_status()
        if self.start_all_requested and self.database_state == "RUNNING":
            self.start_all_requested = False
            self.start_api()
        elif (
            self.start_all_requested
            and time.monotonic() >= self.start_all_deadline
        ):
            self.start_all_requested = False
            messagebox.showerror(
                "SQL Server не запустился",
                "Не удалось запустить службу за 90 секунд. Проверьте состояние "
                "службы и права администратора.",
                parent=self.root,
            )
            self.update_control_states()
        self.root.after(SERVICE_POLL_MILLISECONDS, self.refresh_database_status)

    def api_is_running(self) -> bool:
        return (
            self.api_state in {"RUNNING", "STARTING", "STOPPING"}
            or (
                self.api_process is not None
                and self.api_process.poll() is None
            )
        )

    def update_control_states(self) -> None:
        api_running = self.api_is_running()
        self.start_all_button.configure(
            state=(
                tk.DISABLED
                if self.start_all_requested or (
                    self.database_state == "RUNNING" and api_running
                )
                else tk.NORMAL
            )
        )
        self.stop_all_button.configure(
            state=(
                tk.NORMAL
                if self.database_state == "RUNNING" or api_running
                else tk.DISABLED
            )
        )

    def start_api(self) -> None:
        try:
            self.database_state = query_service_state(self.database_service_name)
        except (OSError, ServiceControlError, subprocess.TimeoutExpired) as error:
            messagebox.showerror(
                "Не удалось проверить базу данных",
                str(error),
                parent=self.root,
            )
            self.update_database_status()
            return
        if self.database_state != "RUNNING":
            messagebox.showwarning(
                "База данных не запущена",
                "Нажмите «Запустить БД и API» и дождитесь готовности сервисов.",
                parent=self.root,
            )
            self.update_database_status()
            return

        if api_is_available():
            self.api_state = "RUNNING"
            self.status.set("API запущено")
            self.update_control_states()
            return
        if self.api_process is not None and self.api_process.poll() is None:
            self.api_state = "STARTING"
            self.status.set("API запускается…")
            self.update_control_states()
            return

        executable = locate_api_server(
            Path(__file__),
            Path(sys.executable),
            getattr(sys, "frozen", False),
        )
        if not executable.is_file():
            messagebox.showerror(
                "API не собрано",
                f"Сначала соберите FORMA API:\n{executable}",
                parent=self.root,
            )
            return

        try:
            self.api_process = subprocess.Popen(
                [str(executable)],
                cwd=executable.parent,
                close_fds=True,
            )
        except OSError as error:
            messagebox.showerror(
                "Не удалось запустить API",
                str(error),
                parent=self.root,
            )
            return

        self.api_state = "STARTING"
        self.api_start_requested = True
        self.api_deadline = time.monotonic() + API_START_TIMEOUT_SECONDS
        self.status.set("API запускается и подключается к базе…")
        self.update_control_states()
        self.root.after(100, self.refresh_api_status)

    def stop_api(self) -> None:
        if self.api_process is None or self.api_process.poll() is not None:
            if api_is_available():
                messagebox.showwarning(
                    "API запущено отдельно",
                    "Это окно не запускало API и не может его остановить.",
                    parent=self.root,
                )
            else:
                self.api_state = "STOPPED"
                self.status.set("API остановлено")
                self.update_control_states()
            return

        try:
            self.api_process.terminate()
        except OSError as error:
            messagebox.showerror(
                "Не удалось остановить API",
                str(error),
                parent=self.root,
            )
            return
        self.api_state = "STOPPING"
        self.api_start_requested = False
        self.status.set("API останавливается…")
        self.update_control_states()
        self.root.after(100, self.refresh_api_status)

    def refresh_api_status(self) -> None:
        process = self.api_process
        process_running = process is not None and process.poll() is None
        available = api_is_available()

        if available:
            self.api_state = "RUNNING"
            self.api_start_requested = False
            self.status.set("API запущено")
        elif process_running:
            if self.api_state != "STOPPING":
                self.api_state = "STARTING"
                self.status.set("API запускается и подключается к базе…")
            if (
                self.api_start_requested
                and time.monotonic() >= self.api_deadline
            ):
                self.api_start_requested = False
                self.status.set("API не ответило. Проверьте подключение к БД.")
                messagebox.showerror(
                    "API не запустилось",
                    "Сервер не ответил за 40 секунд. Проверьте настройки БД "
                    "и журнал %LOCALAPPDATA%\\FORMA\\api.log.",
                    parent=self.root,
                )
                self.stop_api()
                return
        else:
            process_exited = process is not None
            was_starting = self.api_start_requested
            self.api_process = None
            self.api_state = "STOPPED"
            self.api_start_requested = False
            self.status.set("API остановлено")
            if was_starting and not self.stop_all_requested:
                messagebox.showerror(
                    "API не запустилось",
                    "Процесс API завершился до запуска. Проверьте подключение "
                    "к базе и журнал %LOCALAPPDATA%\\FORMA\\api.log.",
                    parent=self.root,
                )
            if process_exited and self.stop_all_requested:
                self.stop_all_requested = False
                self.control_database("stop")
                return
            if self.close_after_stop:
                self.root.destroy()
                return

        self.update_control_states()
        self.root.after(API_POLL_MILLISECONDS, self.refresh_api_status)

    def close_controller(self) -> None:
        if self.api_process is not None and self.api_process.poll() is None:
            self.close_after_stop = True
            self.stop_api()
            return
        self.root.destroy()

    def run(self) -> None:
        self.root.mainloop()


def check_controller() -> int:
    if query_service_state() != "RUNNING":
        print(
            "Server control check requires SQL Server to be running.",
            file=sys.stderr,
        )
        return 1
    if api_is_available():
        print(
            "Server control check requires the FORMA API port to be free.",
            file=sys.stderr,
        )
        return 1

    controller = ServerControl()
    result: dict[str, str | bool] = {"passed": False}
    startup_deadline = time.monotonic() + API_START_TIMEOUT_SECONDS + 5

    def fail(message: str) -> None:
        result["error"] = message
        process = controller.api_process
        if process is not None and process.poll() is None:
            process.terminate()
        controller.root.after(1000, controller.root.destroy)

    def wait_for_stop() -> None:
        process = controller.api_process
        if (
            not api_is_available()
            and (process is None or process.poll() is not None)
        ):
            result["passed"] = True
            controller.root.destroy()
        elif time.monotonic() >= startup_deadline:
            fail("API did not stop after the Stop API button was clicked.")
        else:
            controller.root.after(250, wait_for_stop)

    def wait_for_start() -> None:
        process = controller.api_process
        if api_is_available() and process is not None:
            controller.stop_api()
            controller.root.after(250, wait_for_stop)
        elif process is None or process.poll() is not None:
            fail("One-click start did not launch the API process.")
        elif time.monotonic() >= startup_deadline:
            fail("API health check did not succeed after one-click start.")
        else:
            controller.root.after(250, wait_for_start)

    def start_from_button() -> None:
        controller.start_all_button.invoke()
        controller.root.after(100, wait_for_start)

    try:
        controller.root.after(100, start_from_button)
        controller.run()
    finally:
        process = controller.api_process
        if process is not None and process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)

    if result.get("passed") is True:
        print("OK: One-click start launched SQL-connected API; Stop API closed it.")
        return 0
    print(f"Server control check failed: {result.get('error', 'unknown error')}", file=sys.stderr)
    return 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Start and stop the FORMA desktop server.")
    parser.add_argument("--check", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if sys.platform != "win32":
        print("FORMA server controls are supported on Windows only.", file=sys.stderr)
        return 1
    if args.check:
        return check_controller()
    ServerControl().run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
