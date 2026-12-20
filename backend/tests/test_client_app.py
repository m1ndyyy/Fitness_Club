from unittest.mock import Mock
from urllib.request import urlopen

import client_app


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
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)

    assert "FORMA" in page
    assert "База данных недоступна" in script
