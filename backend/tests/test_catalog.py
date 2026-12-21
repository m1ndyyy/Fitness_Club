from collections.abc import Iterator

import httpx
import pytest
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.pool import StaticPool

pytestmark = pytest.mark.anyio
ROOT = "/api/v1/"
CASES = {
    "trainers": {"trainer_id": 7, "name": "Анна", "specialization": "Йога", "experience_years": None},
    "halls": {"hall_id": 7, "name": "А", "capacity": 20, "description": "Первый этаж",
              "is_available": True, "unavailable_reason": None},
    "class-types": {"type_id": 7, "name": "Йога", "description": None},
    "memberships": {"membership_id": 7, "name": "Старт", "price": "1200.50",
                    "visit_count": 8, "duration_days": 30},
}


@pytest.fixture
def database(monkeypatch: pytest.MonkeyPatch) -> Iterator[Engine]:
    engine = create_engine("sqlite://", poolclass=StaticPool,
                           connect_args={"check_same_thread": False})
    with engine.begin() as conn:
        conn.exec_driver_sql("""
            CREATE TABLE "USERS" (user_id INTEGER PRIMARY KEY, full_name TEXT,
                                 phone TEXT, email TEXT, password_hash TEXT)
        """)
        conn.exec_driver_sql("""
            CREATE TABLE TRAINER (trainer_id INT, user_id INT, specialization TEXT, experience_years INT)
        """)
        conn.exec_driver_sql("""CREATE TABLE HALL (
            hall_id INT, name TEXT, capacity INT, description TEXT,
            is_available BOOLEAN NOT NULL DEFAULT 1, unavailable_reason TEXT)""")
        conn.exec_driver_sql("CREATE TABLE CLASS_TYPE (type_id INT, name TEXT, description TEXT)")
        conn.exec_driver_sql("""
            CREATE TABLE MEMBERSHIP (membership_id INT, name TEXT, price DECIMAL(10,2),
                                     visit_count INT, duration_days INT)
        """)
        conn.exec_driver_sql("""INSERT INTO "USERS" VALUES (42,'Анна','123','a@test.ru','private')""")
        conn.exec_driver_sql("INSERT INTO TRAINER VALUES (7,42,'Йога',NULL)")
        conn.exec_driver_sql("INSERT INTO HALL (hall_id, name, capacity, description) VALUES (7,'А',20,'Первый этаж')")
        conn.exec_driver_sql("INSERT INTO CLASS_TYPE VALUES (7,'Йога',NULL)")
        conn.exec_driver_sql("INSERT INTO MEMBERSHIP VALUES (7,'Старт',1200.50,8,30)")
    monkeypatch.setattr("app.api.routes.catalog.get_engine", lambda: engine)
    yield engine
    engine.dispose()


@pytest.mark.parametrize("path", CASES)
async def test_catalog(client: httpx.AsyncClient, database: Engine, path: str) -> None:
    url = ROOT + path
    listing = await client.get(url)
    assert listing.status_code == 200
    assert listing.json() == [CASES[path]]
    card = await client.get(url + "/7")
    assert card.status_code == 200
    assert card.json() == CASES[path]
    assert (await client.get(url + "/42")).status_code == 404
    assert (await client.get(url + "?offset=1")).json() == []
    assert (await client.post(url)).status_code == 405


async def test_page_order(client: httpx.AsyncClient, database: Engine) -> None:
    with database.begin() as conn:
        conn.exec_driver_sql("INSERT INTO HALL (hall_id, name, capacity, description) VALUES (1,'Б',10,NULL),(3,'А',15,NULL)")
    for offset, expected in enumerate([3, 7, 1]):
        result = await client.get(ROOT + "halls", params={"limit": 1, "offset": offset})
        assert [hall["hall_id"] for hall in result.json()] == [expected]


@pytest.mark.parametrize("suffix", ["/0", "/-1", "/abc", "/99999999999999999999",
                                    "?limit=0", "?limit=101", "?offset=-1"])
async def test_invalid(client: httpx.AsyncClient, database: Engine, suffix: str) -> None:
    assert (await client.get(ROOT + "trainers" + suffix)).status_code == 422


@pytest.mark.parametrize("path", CASES)
async def test_unavailable(client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch, path: str) -> None:
    monkeypatch.setattr("app.api.routes.catalog.get_engine", lambda: None)
    for suffix in ("", "/7"):
        assert (await client.get(ROOT + path + suffix)).status_code == 503


async def test_missing_table(client: httpx.AsyncClient, database: Engine) -> None:
    with database.begin() as conn:
        conn.exec_driver_sql("ALTER TABLE HALL RENAME TO OTHER_HALL")
    response = await client.get(ROOT + "halls")
    assert response.status_code == 503
    assert response.json() == {"detail": "Каталог временно недоступен"}
