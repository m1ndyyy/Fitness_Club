from datetime import datetime

import httpx

from app.core.security import create_access_token

CARDS = "/api/v1/me/memberships"
BOOK = "/api/v1/me/bookings"


def auth(user: int) -> dict[str, str]:
    return {"Authorization": "Bearer " + create_access_token(str(user))}


async def buy(client: httpx.AsyncClient, user: int = 1) -> int:
    result = await client.post(
        f"/api/v1/staff/clients/{user}/memberships",
        headers=auth(3),
        json={"membership_id": 1, "method": "card"},
    )
    assert result.status_code == 201
    data = result.json()["membership"]
    assert data["remaining_visits"] == 2
    assert (datetime.fromisoformat(data["end_date"]) - datetime.fromisoformat(data["start_date"])).days == 9
    return data["client_membership_id"]


async def reserve(client: httpx.AsyncClient, card: int, user: int = 1, session: int = 1) -> httpx.Response:
    return await client.post(BOOK, headers=auth(user),
                             json={"client_membership_id": card, "session_id": session})


async def balance(client: httpx.AsyncClient, user: int = 1) -> int:
    return (await client.get(CARDS, headers=auth(user))).json()[0]["remaining_visits"]
