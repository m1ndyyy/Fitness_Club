"""Проверка локального демонабора сразу после запуска demo.py."""
import json

import httpx
import pytest

from app.repositories.users import get_engine
from demo import FILE, SCHEDULE


@pytest.mark.anyio
async def test_demo_roles(client: httpx.AsyncClient) -> None:
    engine = get_engine()
    if engine is None or engine.dialect.name != "mssql" or not FILE.exists():
        pytest.skip("Демонстрационные аккаунты не настроены")
    saved = json.loads(FILE.read_text(encoding="utf-8"))
    with engine.connect() as conn:
        name, local = conn.exec_driver_sql(
            "SELECT DB_NAME(), CAST(SERVERPROPERTY('IsLocalDB') AS int)"
        ).one()
        if not local or name != saved["database"] or not name.startswith("FitnessClub_Test_"):
            pytest.skip("Другая база")

    root = "/api/v1"
    assert (await client.get(root + "/sessions")).status_code == 200
    assert (await client.get(root + "/me")).status_code == 401
    headers = {}
    profiles = {}
    for role in ("client", "manager", "admin"):
        result = await client.post(root + "/auth/login", json=saved["accounts"][role])
        assert result.status_code == 200
        headers[role] = {"Authorization": "Bearer " + result.json()["access_token"]}
        profile = await client.get(root + "/me", headers=headers[role])
        assert profile.json()["role"] == role
        profiles[role] = profile.json()

    admin = root + "/admin/schedules"
    manager = root + "/bookings?client_id=" + str(profiles["client"]["user_id"])
    member = root + "/me/memberships"
    for path, allowed in [(admin, "admin"), (manager, "manager"), (member, "client")]:
        for role, auth in headers.items():
            response = await client.get(path, headers=auth)
            assert response.status_code == (200 if role == allowed else 403)
            if role == allowed:
                assert response.json()
    schedules = (await client.get(admin + "?limit=100", headers=headers["admin"])).json()
    assert any(item["name"] == SCHEDULE for item in schedules)
    for auth in headers.values():
        assert (await client.post(root + "/auth/logout", headers=auth)).status_code == 204
        assert (await client.get(root + "/me", headers=auth)).status_code == 401
