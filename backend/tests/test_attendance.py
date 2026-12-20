import asyncio

import httpx
import pytest
from sqlalchemy.engine import Engine

from tests.booking_helpers import BOOK, auth, balance, buy, reserve

pytestmark = pytest.mark.anyio
MANAGER = "/api/v1/bookings"
MARK = MANAGER + "/1/attendance"
CREATE = BOOK + "/1/reviews"
REVIEWS = "/api/v1/me/reviews"


@pytest.fixture
async def started(client: httpx.AsyncClient, db: Engine) -> None:
    card = await buy(client)
    assert (await reserve(client, card)).status_code == 201
    with db.begin() as conn:
        conn.exec_driver_sql("UPDATE CLASS_SESSION SET start_at='2000-01-01 10:00:00'")


@pytest.mark.usefixtures("started")
async def test_attendance(client: httpx.AsyncClient) -> None:
    manager = auth(4)
    for user in [1, 2]:
        response = await client.get(MANAGER, params={"client_id": user}, headers=manager)
        assert response.status_code == 200
        assert [r["user_id"] for r in response.json()] == ([1] if user == 1 else [])
    marks = await asyncio.gather(*(client.put(MARK, headers=manager) for _ in range(2)))
    assert [r.status_code for r in marks] == [200, 200]
    assert marks[0].json() == marks[1].json()
    assert marks[0].json()["attendance"] == "attended"
    assert marks[0].json()["marked_by"] == 4
    assert marks[0].json()["status"] == "confirmed"
    assert (await client.delete(BOOK + "/1", headers=auth(1))).status_code == 409
    assert await balance(client) == 1


async def test_denied_mark(client: httpx.AsyncClient, db: Engine) -> None:
    assert (await client.put(MARK, headers=auth(4))).status_code == 404
    card = await buy(client)
    await reserve(client, card)
    assert (await client.put(MARK, headers=auth(4))).status_code == 409
    assert (await client.delete(BOOK + "/1", headers=auth(1))).status_code == 204
    with db.begin() as conn:
        conn.exec_driver_sql("UPDATE CLASS_SESSION SET start_at='2000-01-01 10:00:00'")
    assert (await client.put(MARK, headers=auth(4))).status_code == 409
    assert await balance(client) == 2


@pytest.mark.usefixtures("started")
async def test_reviews(client: httpx.AsyncClient) -> None:
    data = {"rating": 5, "comment": " Отлично "}
    assert (await client.post(CREATE, json=data, headers=auth(1))).status_code == 409
    assert (await client.put(MARK, headers=auth(4))).status_code == 200
    assert (await client.post(CREATE, json=data, headers=auth(2))).status_code == 404
    responses = await asyncio.gather(*(client.post(CREATE, json=data, headers=auth(1)) for _ in range(2)))
    assert sorted(r.status_code for r in responses) == [201, 409]
    review = next(r.json() for r in responses if r.status_code == 201)
    assert review["comment"] == "Отлично"
    assert (await client.get(REVIEWS, headers=auth(1))).json() == [review]
    assert (await client.get(REVIEWS, headers=auth(2))).json() == []
    url = f"{REVIEWS}/{review['review_id']}"
    assert (await client.patch(url, json=data, headers=auth(2))).status_code == 404
    assert (await client.delete(url, headers=auth(2))).status_code == 404
    for invalid in [{}, {"rating": None}, {"rating": 6}, {"booking_id": 2}]:
        assert (await client.patch(url, json=invalid, headers=auth(1))).status_code == 422
    changed = await client.patch(url, json={"rating": 1}, headers=auth(1))
    assert changed.json() == {**review, "rating": 1}
    cleared = await client.patch(url, json={"comment": None}, headers=auth(1))
    assert cleared.json() == {**review, "rating": 1, "comment": None}
    assert (await client.delete(url, headers=auth(1))).status_code == 204
    assert (await client.get(REVIEWS, headers=auth(1))).json() == []


@pytest.mark.parametrize("rating", [0, 6, True, 2.5, "5", None])
async def test_rating(client: httpx.AsyncClient, db: Engine, rating: object) -> None:
    response = await client.post(CREATE, headers=auth(1), json={"rating": rating})
    assert response.status_code == 422


@pytest.mark.parametrize("user", [None, 1, 3, 4])
async def test_roles(client: httpx.AsyncClient, db: Engine, user: int | None) -> None:
    headers = auth(user) if user else {}
    denied = 403 if user else 401
    if user != 4:
        assert (await client.get(MANAGER + "?client_id=1", headers=headers)).status_code == denied
        assert (await client.put(MARK, headers=headers)).status_code == denied
    if user != 1:
        assert (await client.get(REVIEWS, headers=headers)).status_code == denied
        assert (await client.post(CREATE, json={"rating": 5}, headers=headers)).status_code == denied


@pytest.mark.usefixtures("started")
async def test_no_show(client: httpx.AsyncClient) -> None:
    result = await client.put(MARK + "?outcome=no_show", headers=auth(4))
    assert result.status_code == 200
    assert result.json()["attendance"] == "no_show"
    assert result.json()["marked_by"] == 4
    assert (await client.put(MARK, headers=auth(4))).status_code == 409
    assert (await client.post(CREATE, json={"rating": 5}, headers=auth(1))).status_code == 409
