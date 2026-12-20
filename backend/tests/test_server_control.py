import subprocess
from pathlib import Path

import pytest

import server_control
from server_control import (
    ServiceControlError,
    ServerControl,
    locate_api_server,
    locate_application,
)


def test_source_controller_finds_built_application(tmp_path: Path) -> None:
    backend = tmp_path / "backend"
    controller = backend / "server_control.py"
    python = backend / ".venv" / "Scripts" / "python.exe"

    assert locate_application(controller, python, False) == (
        backend / "dist" / "FORMA-Desktop" / "FORMA-Desktop.exe"
    )


def test_packaged_controller_finds_sibling_application(tmp_path: Path) -> None:
    controller = (
        tmp_path
        / "dist"
        / "FORMA-Server-Control-Next"
        / "FORMA-Server-Control-Next.exe"
    )

    assert locate_application(controller, controller, True) == (
        tmp_path / "dist" / "FORMA-Desktop" / "FORMA-Desktop.exe"
    )


def test_packaged_controller_finds_sibling_api(tmp_path: Path) -> None:
    controller = (
        tmp_path
        / "dist"
        / "FORMA-Server-Control-Next"
        / "FORMA-Server-Control-Next.exe"
    )

    assert locate_api_server(controller, controller, True) == (
        tmp_path / "dist" / "FORMA-API" / "FORMA-API.exe"
    )


def test_start_all_starts_api_only_after_database_is_running(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    controller = ServerControl.__new__(ServerControl)
    controller.database_service_name = "MSSQL$SQLEXPRESS"
    controller.database_state = "UNKNOWN"
    controller.start_all_requested = False
    controller.start_all_deadline = 0.0
    controller.update_database_status = lambda: None
    calls: list[str] = []
    controller.start_api = lambda: calls.append("api")
    monkeypatch.setattr(server_control, "query_service_state", lambda _name: "STOPPED")
    controller.control_database = lambda action: calls.append(action)

    controller.start_all()

    assert calls == ["start"]
    assert controller.start_all_requested is True


def test_refresh_database_starts_api_after_service_reports_running() -> None:
    controller = ServerControl.__new__(ServerControl)
    controller.start_all_requested = True
    controller.start_all_deadline = server_control.time.monotonic() + 10
    controller.database_state = "START_PENDING"
    controller.update_database_status = lambda: setattr(
        controller, "database_state", "RUNNING"
    )
    controller.root = type("Root", (), {"after": lambda *_args: None})()
    calls: list[str] = []
    controller.start_api = lambda: calls.append("api")

    controller.refresh_database_status()

    assert calls == ["api"]
    assert controller.start_all_requested is False


def test_stop_all_stops_api_before_database(monkeypatch: pytest.MonkeyPatch) -> None:
    class Process:
        returncode = None

        def poll(self):
            return self.returncode

        def terminate(self):
            self.returncode = 0

    class Status:
        def set(self, _value):
            pass

    controller = ServerControl.__new__(ServerControl)
    process = Process()
    controller.api_process = process
    controller.api_state = "RUNNING"
    controller.api_start_requested = False
    controller.stop_all_requested = False
    controller.close_after_stop = False
    controller.status = Status()
    controller.root = type("Root", (), {"after": lambda *_args: None})()
    controller.update_control_states = lambda: None
    calls: list[str] = []
    controller.control_database = lambda action: calls.append(action)
    monkeypatch.setattr(server_control, "api_is_available", lambda: False)

    controller.stop_all()

    assert process.returncode == 0
    assert calls == []

    controller.refresh_api_status()

    assert calls == ["stop"]


def test_query_service_state_reads_running_service(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(server_control.sys, "platform", "win32")
    monkeypatch.setattr(
        server_control,
        "_run_service_command",
        lambda *args: subprocess.CompletedProcess(
            args,
            0,
            "[SC] QueryServiceStatus SUCCESS\r\nСОСТОЯНИЕ : 4 RUNNING",
            "",
        ),
    )

    assert server_control.query_service_state("MSSQL$SQLEXPRESS") == "RUNNING"


def test_query_service_state_reports_missing_instance(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(server_control.sys, "platform", "win32")
    monkeypatch.setattr(
        server_control,
        "_run_service_command",
        lambda *args: subprocess.CompletedProcess(
            args,
            1060,
            "",
            "[SC] OpenService FAILED 1060: The specified service does not exist.",
        ),
    )

    assert server_control.query_service_state("MSSQL$MISSING") == "NOT_INSTALLED"


def test_start_service_reports_admin_requirement(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(server_control.sys, "platform", "win32")

    def run_service_command(*args: str) -> subprocess.CompletedProcess[str]:
        if args[0] == "query":
            return subprocess.CompletedProcess(
                args,
                0,
                "[SC] QueryServiceStatus SUCCESS\r\nSTATE : 1 STOPPED",
                "",
            )
        return subprocess.CompletedProcess(
            args,
            5,
            "",
            "[SC] OpenService FAILED 5: Access is denied.",
        )

    monkeypatch.setattr(server_control, "_run_service_command", run_service_command)
    with pytest.raises(ServiceControlError, match="администратора"):
        server_control.set_service_state("start", "MSSQL$SQLEXPRESS")
