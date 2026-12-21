from datetime import date

import httpx
import pytest

from app.api.routes.schedule import get_schedule_repository
from app.main import app
from app.repositories.schedule import SessionRecord

pytestmark = pytest.mark.anyio
URL = "/api/v1/sessions"


def row(number: int, start: str, trainer: int = 1, kind: int = 1) -> SessionRecord:
    return SessionRecord.model_validate({
        "id": number, "starts_at": "2026-12-" + start + ":00+07:00",
        "title": "Баланс" if number == 2 else "Тренировка",
        "duration_min": 45,
        "trainer_id": trainer, "class_type_id": kind,
        "trainer": "Анна" if trainer == 1 else "Иван",
        "class_type": "Йога" if kind == 1 else "Бокс",
        "hall": "А", "free_seats": 0,
    })


class TestRepository:
    rows = [
        row(3, "21T10:00", trainer=2), row(2, "21T10:00"),
        row(1, "21T00:00", kind=2), row(4, "22T00:00"),
    ]

    def list_sessions(self, day: date | None) -> list[SessionRecord]:
        return [s for s in self.rows if day is None or s.starts_at.date() == day]

    def get_session(self, session_id: int) -> SessionRecord | None:
        return next((s for s in self.rows if s.id == session_id), None)


@pytest.fixture
def schedule(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(app.dependency_overrides, get_schedule_repository, TestRepository)


@pytest.mark.usefixtures("schedule")
@pytest.mark.parametrize(("params", "ids", "total"), [
    ({}, [1, 2, 3, 4], 4),
    ({"date": "2026-12-21"}, [1, 2, 3], 3),
    ({"sort": "-starts_at"}, [4, 2, 3, 1], 4),
    ({"limit": 2, "offset": 1}, [2, 3], 4),
    ({"offset": 4}, [], 4),
    ({"q": "  ЙОг ", "trainer_id": 1, "date": "2026-12-21"}, [2], 1),
    ({"q": "БАЛан"}, [2], 1),
    ({"class_type_id": 2}, [1], 1),
    ({"class_type_id": 2, "q": "йога"}, [], 0),
])
async def test_search(
    client: httpx.AsyncClient, params: dict[str, str | int], ids: list[int], total: int
) -> None:
    response = await client.get(URL, params=params)
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == total
    assert [item["id"] for item in data["items"]] == ids
    assert all("trainer_id" not in item for item in data["items"])


@pytest.mark.usefixtures("schedule")
async def test_card(client: httpx.AsyncClient) -> None:
    response = await client.get(URL + "/2")
    assert response.status_code == 200
    assert response.json() == {
        "id": 2, "starts_at": "2026-12-21T10:00:00+07:00", "class_type": "Йога",
        "title": "Баланс", "duration_min": 45, "description": None, "photo_url": None,
        "trainer": "Анна", "hall": "А", "free_seats": 0,
        "hall_available": True, "hall_unavailable_reason": None,
    }
    assert (await client.get(URL + "/99")).status_code == 404


@pytest.mark.parametrize("suffix", ["/0", "/abc", "?limit=101", "?date=2026-02-30", "?bad=1"])
async def test_invalid_request(client: httpx.AsyncClient, suffix: str) -> None:
    assert (await client.get(URL + suffix)).status_code == 422


@pytest.mark.parametrize("suffix", ["", "/1"])
async def test_unavailable(
    client: httpx.AsyncClient, suffix: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("app.api.routes.schedule.get_engine", lambda: None)
    response = await client.get(URL + suffix)
    assert response.status_code == 503
    assert response.json()["detail"] == "Расписание временно недоступно"


async def test_schedule_docs(client: httpx.AsyncClient) -> None:
    paths = (await client.get("/openapi.json")).json()["paths"]
    assert {p["name"] for p in paths[URL]["get"]["parameters"]} == {
        "date", "trainer_id", "class_type_id", "sort", "q", "offset", "limit",
    }
    assert {"200", "404", "422", "503"} <= paths[URL + "/{session_id}"]["get"]["responses"].keys()
