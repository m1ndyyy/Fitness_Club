from datetime import date

import pytest
from pydantic import ValidationError

from app.schemas.schedule import SchedulePage, ScheduleQuery, SessionSummary


def test_schedule_defaults() -> None:
    query = ScheduleQuery()
    assert (query.sort, query.limit, query.offset) == ("starts_at", 20, 0)
    assert SchedulePage(items=[], total=0).model_dump() == {"items": [], "total": 0}


def test_schedule_filters() -> None:
    query = ScheduleQuery.model_validate({
        "date": "2026-12-21", "q": " йога ", "trainer_id": "2",
        "class_type_id": "3", "sort": "-starts_at", "limit": "100", "offset": "5",
    })
    assert query.date == date(2026, 12, 21)
    assert (query.q, query.trainer_id, query.class_type_id) == ("йога", 2, 3)
    assert (query.sort, query.limit, query.offset) == ("-starts_at", 100, 5)


@pytest.mark.parametrize("params", [
    {"limit": 0}, {"limit": 101}, {"offset": -1}, {"date": "2026-02-29"},
    {"q": " "}, {"trainer_id": 0}, {"class_type_id": -1},
    {"sort": "unknown"}, {"unexpected": 1},
])
def test_invalid_filters(params: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        ScheduleQuery.model_validate(params)


def test_session_response() -> None:
    session = SessionSummary.model_validate({
        "id": 1, "starts_at": "2026-12-21T18:00:00+07:00", "class_type": "Йога",
        "title": "Баланс", "duration_min": 45,
        "trainer": "Анна", "hall": "А", "free_seats": 0,
    })
    page = SchedulePage(items=[session], total=4)
    assert page.model_dump(mode="json")["items"][0]["starts_at"].endswith("+07:00")
    for invalid in (
        {"free_seats": -1}, {"starts_at": "2026-12-21T18:00:00"},
        {"duration_min": 0}, {"title": ""}, {"title": "а" * 121},
    ):
        with pytest.raises(ValidationError):
            SessionSummary.model_validate(session.model_dump() | invalid)
