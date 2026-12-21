from unittest.mock import Mock
from urllib.request import urlopen

import client_app
import pytest


def test_client_opens_local_ui_without_api(
    monkeypatch,
) -> None:
    server = Mock()
    thread = Mock()
    create_window = Mock()
    api_check = Mock(side_effect=AssertionError("API must not gate app launch"))
    monkeypatch.setattr(
        client_app,
        "start_frontend_server",
        lambda: (server, thread),
    )
    monkeypatch.setattr(client_app.webview, "create_window", create_window)
    monkeypatch.setattr(client_app.webview, "start", lambda: None)
    monkeypatch.setattr(client_app, "api_is_available", api_check)

    assert client_app.main() == 0

    assert create_window.call_args.args[1] == client_app.CLIENT_UI_URL
    assert create_window.call_args.kwargs["maximized"] is True
    assert create_window.call_args.kwargs["background_color"] == "#F3F2ED"
    assert isinstance(
        create_window.call_args.kwargs["js_api"],
        client_app.RememberedAccountStore,
    )
    api_check.assert_not_called()
    server.shutdown.assert_called_once_with()
    server.server_close.assert_called_once_with()
    thread.join.assert_called_once_with(timeout=3)


def test_local_ui_server_serves_login_shell() -> None:
    server, thread = client_app.start_frontend_server(port=0)
    base_url = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        with urlopen(base_url) as response:
            page = response.read().decode("utf-8")
        with urlopen(base_url + "/static/app.js") as response:
            script = response.read().decode("utf-8")
        with urlopen(base_url + "/static/styles.css") as response:
            styles = response.read().decode("utf-8")
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)

    assert "FORMA" in page
    assert "База данных недоступна" in script
    assert "Недавние аккаунты" in script
    assert "защищённом хранилище Windows" in script
    assert "scrollbar-width: none" in styles
    assert "overflow-y: auto" in styles
    assert "html::-webkit-scrollbar" in styles


def test_remembered_accounts_are_deduplicated_and_removed(tmp_path) -> None:
    credentials = {}
    backend = Mock()
    backend.get_password.side_effect = lambda _service, email: credentials.get(email)
    backend.set_password.side_effect = lambda _service, email, password: credentials.__setitem__(email, password)
    backend.delete_password.side_effect = lambda _service, email: credentials.pop(email, None)
    store = client_app.RememberedAccountStore(
        tmp_path / "user-a" / "remembered-accounts.json",
        credential_backend=backend,
    )

    assert store.get_accounts() == []
    assert store.remember_account("one@example.com") == ["one@example.com"]
    assert store.remember_credentials("one@example.com", "first secret") == [
        "one@example.com",
    ]
    assert store.remember_account("two@example.com") == [
        "two@example.com",
        "one@example.com",
    ]
    assert store.remember_credentials("two@example.com", "second secret") == [
        "two@example.com",
        "one@example.com",
    ]
    assert store.get_password("one@example.com") == "first secret"
    assert store.get_password("TWO@example.com") == "second secret"
    assert store.remember_account("ONE@example.com") == [
        "ONE@example.com",
        "two@example.com",
    ]
    assert "first secret" not in store.path.read_text(encoding="utf-8")
    assert "second secret" not in store.path.read_text(encoding="utf-8")
    store.forget_password("one@example.com")
    assert store.get_password("one@example.com") is None
    assert store.remove_account("one@example.com") == ["two@example.com"]


def test_remembered_accounts_are_isolated_by_profile(tmp_path) -> None:
    first_user = client_app.RememberedAccountStore(
        tmp_path / "user-a" / "remembered-accounts.json",
    )
    second_user = client_app.RememberedAccountStore(
        tmp_path / "user-b" / "remembered-accounts.json",
    )

    first_user.remember_account("one@example.com")

    assert first_user.get_accounts() == ["one@example.com"]
    assert second_user.get_accounts() == []


def test_remembered_account_cache_uses_current_windows_profile(
    tmp_path,
    monkeypatch,
) -> None:
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "windows-user"))

    store = client_app.RememberedAccountStore()

    assert store.path == (
        tmp_path / "windows-user" / "FORMA" / "remembered-accounts.json"
    )


def test_remembered_accounts_reject_invalid_emails(tmp_path) -> None:
    store = client_app.RememberedAccountStore(
        tmp_path / "remembered-accounts.json",
    )

    with pytest.raises(ValueError, match="корректный email"):
        store.remember_account("not-an-email")
