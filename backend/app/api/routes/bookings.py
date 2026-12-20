from collections.abc import Iterator
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from app.api.auth import require_roles
from app.repositories.bookings import transaction
from app.repositories import staff as staff_repository
from app.repositories.users import get_engine
from app.schemas.auth import Profile, Role
from app.schemas.bookings import Booking, ClientMembership, Id, Purchase, Reservation
from app.schemas.staff import ClientVisitItem
from app.services import bookings

router = APIRouter(prefix="/me", tags=["Абонементы и записи"], responses={
    401: {"description": "Требуется вход"}, 403: {"description": "Только для клиентов"},
    404: {"description": "Запись не найдена"}, 409: {"description": "Операция недоступна"},
    503: {"description": "База данных недоступна"},
})
Client = Annotated[Profile, Depends(require_roles(Role.CLIENT))]


def database() -> Iterator[Engine]:
    try:
        engine = get_engine()
        if engine is None:
            raise HTTPException(503, "База данных недоступна")
        yield engine
    except (SQLAlchemyError, ImportError):
        raise HTTPException(503, "Не удалось выполнить операцию с базой данных") from None


Database = Annotated[Engine, Depends(database)]


@router.post("/memberships", status_code=201, summary="Оформить абонемент без онлайн-оплаты")
def purchase(
    data: Purchase, client: Client, engine: Database,
    idempotency_key: Annotated[str | None, Header(
        pattern=r"^[a-zA-Z0-9._:-]{1,128}$", description="Уникальный ключ одной операции покупки"
    )] = None,
) -> ClientMembership:
    return bookings.purchase(engine, client.user_id, data.membership_id, idempotency_key)


@router.get("/memberships", summary="Мои абонементы")
def memberships(client: Client, engine: Database) -> list[ClientMembership]:
    with transaction(engine, write=False) as db:
        return [ClientMembership.model_validate(r) for r in db.history(db.t.card, client.user_id)]


@router.post("/bookings", status_code=201, summary="Записаться на занятие")
def reserve(data: Reservation, client: Client, engine: Database) -> Booking:
    return bookings.reserve(engine, client.user_id, data)


@router.get("/bookings", summary="Мои записи")
def history(client: Client, engine: Database) -> list[Booking]:
    with transaction(engine, write=False) as db:
        return [Booking.model_validate(r) for r in db.history(db.t.booking, client.user_id)]


@router.get("/visits", summary="Моя история посещений")
def visit_history(client: Client, engine: Database) -> list[ClientVisitItem]:
    _, _, visits = staff_repository.client_detail(engine, client.user_id)
    return [ClientVisitItem.model_validate(row) for row in visits]


@router.delete("/bookings/{booking_id}", status_code=204, summary="Отменить запись до начала занятия")
def cancel(booking_id: Id, client: Client, engine: Database) -> None:
    bookings.cancel(engine, client.user_id, booking_id)
