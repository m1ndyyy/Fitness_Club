import httpx
import pytest
from sqlalchemy import create_engine
from sqlalchemy.exc import SQLAlchemyError

pytestmark = pytest.mark.anyio


async def test_health(client: httpx.AsyncClient) -> None:
    response = await client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_readiness_requires_database(client: httpx.AsyncClient, monkeypatch) -> None:
    monkeypatch.setattr("app.api.routes.health.get_engine", lambda: None)

    response = await client.get("/api/v1/ready")

    assert response.status_code == 503
    assert response.json()["detail"] == "База данных не настроена."


async def test_readiness_checks_database_connection(
    client: httpx.AsyncClient,
    monkeypatch,
) -> None:
    engine = create_engine("sqlite://")
    monkeypatch.setattr("app.api.routes.health.get_engine", lambda: engine)
    try:
        response = await client.get("/api/v1/ready")
    finally:
        engine.dispose()

    assert response.status_code == 200
    assert response.json() == {"status": "ready", "database": "connected"}


async def test_readiness_reports_database_connection_failure(
    client: httpx.AsyncClient,
    monkeypatch,
) -> None:
    class UnavailableEngine:
        def connect(self):
            raise SQLAlchemyError("private connection detail")

    monkeypatch.setattr(
        "app.api.routes.health.get_engine",
        lambda: UnavailableEngine(),
    )

    response = await client.get("/api/v1/ready")

    assert response.status_code == 503
    assert response.json()["detail"] == "База данных недоступна."
    assert "private connection detail" not in response.text


async def test_swagger(client: httpx.AsyncClient) -> None:
    response = await client.get("/docs")
    assert response.status_code == 200
    assert "swagger-ui" in response.text


async def test_redoc(client: httpx.AsyncClient) -> None:
    response = await client.get("/redoc")
    assert response.status_code == 200
    assert "redoc" in response.text


async def test_openapi(client: httpx.AsyncClient) -> None:
    response = await client.get("/openapi.json")
    assert response.status_code == 200
    schema = response.json()
    assert schema["info"]["version"] == "0.1.0"
    assert "get" in schema["paths"]["/api/v1/health"]
