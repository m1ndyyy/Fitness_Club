import httpx
import pytest
from pydantic import ValidationError

from app.core.config import Settings, settings

pytestmark = pytest.mark.anyio
ORIGIN = "http://localhost:5173"
ROOT = "/api/v1"


@pytest.mark.parametrize("method", ["GET", "POST", "PUT", "PATCH", "DELETE"])
async def test_preflight(client: httpx.AsyncClient, method: str) -> None:
    response = await client.options(ROOT + "/me/memberships", headers={
        "Origin": ORIGIN, "Access-Control-Request-Method": method,
        "Access-Control-Request-Headers": "authorization,content-type,idempotency-key",
    })
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == ORIGIN
    assert "access-control-allow-credentials" not in response.headers


async def test_disallowed(client: httpx.AsyncClient) -> None:
    headers = {"Origin": "https://example.invalid", "Access-Control-Request-Method": "POST"}
    response = await client.options(ROOT + "/auth/login", headers=headers)
    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers
    actual = await client.get(ROOT + "/health", headers=headers)
    assert "access-control-allow-origin" not in actual.headers


@pytest.mark.parametrize("origin", ["*", "https://*.test", "http://localhost:3000/path", "file:///tmp"])
async def test_origin_settings(origin: str) -> None:
    with pytest.raises(ValidationError):
        Settings(cors_origins=[origin], secret_key=settings.secret_key)


async def test_errors(client: httpx.AsyncClient) -> None:
    for path, code in [("/missing", 404), ("/auth/login", 405), ("/me", 401), ("/sessions/0", 422)]:
        result = await client.get(ROOT + path, headers={"Origin": ORIGIN})
        assert result.status_code == code
        assert result.headers["access-control-allow-origin"] == ORIGIN
        assert isinstance(result.json()["detail"], str)
        if code == 405:
            assert "POST" in result.headers["allow"]
        if code == 422:
            assert result.json()["errors"][0]["loc"] == ["path", "session_id"]
    result = await client.post(ROOT + "/auth/login", json={"password": "do-not-echo"})
    assert result.status_code == 422 and "do-not-echo" not in result.text
    assert set(result.json()["errors"][0]) == {"loc", "type"}


async def test_safe_failure(client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch,
                            caplog: pytest.LogCaptureFixture) -> None:
    def failure() -> None:
        raise RuntimeError("private-test-value")

    monkeypatch.setattr("app.api.routes.catalog.get_engine", failure)
    result = await client.get(ROOT + "/halls", headers={"Origin": ORIGIN})
    assert result.status_code == 500
    assert result.headers["access-control-allow-origin"] == ORIGIN
    assert set(result.json()) == {"detail"}
    assert "private-test-value" not in result.text + caplog.text
    assert "RuntimeError" in caplog.text
