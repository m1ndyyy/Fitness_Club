from collections.abc import Iterator
from datetime import UTC, datetime

import httpx
import jwt
import pytest
from fastapi import Depends, FastAPI
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.pool import StaticPool

from app.api.auth import require_roles
from app.core.config import settings
from app.core.security import create_access_token, decode_access_token, hash_password
from app.schemas.auth import Role

pytestmark = pytest.mark.anyio
LOGIN = "/api/v1/auth/login"
ME = "/api/v1/me"
PASSWORD = "example-test-password"


@pytest.fixture(scope="module")
def hashed() -> str:
    return hash_password(PASSWORD)


@pytest.fixture
def database(monkeypatch: pytest.MonkeyPatch, hashed: str) -> Iterator[Engine]:
    engine = create_engine("sqlite://", poolclass=StaticPool,
                           connect_args={"check_same_thread": False})
    with engine.begin() as conn:
        conn.exec_driver_sql("""
            CREATE TABLE "USERS" (
                user_id INTEGER PRIMARY KEY, full_name TEXT, email TEXT UNIQUE,
                password_hash TEXT, phone TEXT, role TEXT, created_at DATETIME
            )
        """)
        for index, role in enumerate(["Client", "Manager", "Admin", "Guest", "Other"], 1):
            conn.execute(text("""
                INSERT INTO "USERS" VALUES
                (:id, 'Анна', :email, :hashed, NULL, :role, '2026-01-01 10:00:00')
            """), dict(id=index, email=f"{index}@club.test", hashed=hashed, role=role))
    monkeypatch.setattr("app.api.auth.get_engine", lambda: engine)
    yield engine
    engine.dispose()


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.parametrize(("number", "role"), [(1, "client"), (2, "manager"), (3, "admin")])
async def test_login_profile(client: httpx.AsyncClient, database: Engine, number: int, role: str) -> None:
    email = f"{number}@club.test"
    result = await client.post(LOGIN, json={"email": email, "password": PASSWORD})
    assert result.status_code == 200
    assert result.headers["cache-control"] == "no-store"
    data = result.json()
    assert data["token_type"] == "bearer"
    assert data["expires_in"] == settings.access_token_expire_minutes * 60
    profile = await client.get(ME + "?user_id=9", headers=bearer(data["access_token"]))
    assert profile.status_code == 200
    assert profile.json() == {
        "user_id": number, "email": email, "role": role, "name": "Анна",
        "phone": None, "created_at": "2026-01-01T10:00:00",
    }


@pytest.mark.parametrize(("number", "password"), [(1, "wrong"), (4, PASSWORD), (5, PASSWORD), (8, PASSWORD)])
async def test_denied(client: httpx.AsyncClient, database: Engine, number: int, password: str) -> None:
    result = await client.post(LOGIN, json={"email": f"{number}@club.test", "password": password})
    assert result.status_code == 401
    assert result.json() == {"detail": "Неверная почта или пароль"}


@pytest.mark.parametrize("subject", ["4", "5", "99", "-1", "abc", "0"])
async def test_bad_subject(client: httpx.AsyncClient, database: Engine, subject: str) -> None:
    result = await client.get(ME, headers=bearer(create_access_token(subject)))
    assert result.status_code == 401


async def test_tokens(client: httpx.AsyncClient) -> None:
    now = int(datetime.now(UTC).timestamp())
    expired = jwt.encode({**decode_access_token(create_access_token("1")), "iat": now - 60, "exp": now - 1},
                         settings.secret_key.get_secret_value(), algorithm="HS256")
    for headers in ({}, bearer("broken"), bearer(expired), {"Authorization": "Basic abc"}):
        result = await client.get(ME, headers=headers)
        assert result.status_code == 401
        assert result.headers["www-authenticate"] == "Bearer"


async def test_role_changes(database: Engine) -> None:
    app = FastAPI()

    @app.get("/staff", dependencies=[Depends(require_roles(Role.MANAGER))])
    def staff() -> bool:
        return True

    headers = bearer(create_access_token("2"))
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as api:
        for role, expected in [("Manager", 200), ("Client", 403), ("Admin", 403), ("Guest", 401)]:
            with database.begin() as conn:
                conn.execute(text('UPDATE "USERS" SET role=:role WHERE user_id=2'), {"role": role})
            assert (await api.get("/staff", headers=headers)).status_code == expected


async def test_no_database(client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.api.auth.get_engine", lambda: None)
    data = {"email": "1@club.test", "password": PASSWORD}
    assert (await client.post(LOGIN, json=data)).status_code == 503
    assert (await client.get(ME, headers=bearer(create_access_token("1")))).status_code == 503


async def test_input(client: httpx.AsyncClient) -> None:
    for data in ({"email": "bad", "password": PASSWORD}, {"password": PASSWORD},
                 {"email": "1@club.test", "password": PASSWORD, "role": "admin"},
                 {"email": "1@club.test", "password": PASSWORD * 100}):
        result = await client.post(LOGIN, json=data)
        assert result.status_code == 422
        assert PASSWORD not in result.text


async def test_auth_docs(client: httpx.AsyncClient) -> None:
    paths = (await client.get("/openapi.json")).json()["paths"]
    assert paths[ME]["get"]["security"] == [{"HTTPBearer": []}]
    assert "security" not in paths[LOGIN]["post"]
    assert "security" not in paths["/api/v1/auth/register"]["post"]
    assert "security" not in paths["/api/v1/sessions"]["get"]


async def test_missing_user_table(client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch) -> None:
    engine = create_engine("sqlite://")
    monkeypatch.setattr("app.api.auth.get_engine", lambda: engine)
    result = await client.post(LOGIN, json={"email": "1@club.test", "password": PASSWORD})
    assert result.status_code == 503
    assert "SELECT" not in result.text
    engine.dispose()


async def test_logout_one_session(client: httpx.AsyncClient, database: Engine) -> None:
    data = {"email": "1@club.test", "password": PASSWORD}
    first = (await client.post(LOGIN, json=data)).json()["access_token"]
    second = (await client.post(LOGIN, json=data)).json()["access_token"]
    assert first != second
    logout = "/api/v1/auth/logout"
    assert (await client.get(ME, headers=bearer(first))).status_code == 200
    response = await client.post(logout, headers=bearer(first))
    assert response.status_code == 204 and not response.content
    assert (await client.get(ME, headers=bearer(first))).status_code == 401
    assert (await client.get(ME, headers=bearer(second))).status_code == 200
    for headers in [{}, bearer(first), bearer("broken")]:
        result = await client.post(logout, headers=headers)
        assert result.status_code == 401
        assert result.headers["www-authenticate"] == "Bearer"
