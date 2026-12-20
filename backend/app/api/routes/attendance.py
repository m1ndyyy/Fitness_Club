from typing import Annotated, Literal

from fastapi import APIRouter, Depends

from app.api.auth import require_roles
from app.api.routes.bookings import Client, Database
from app.repositories.attendance import owned_reviews, review_table
from app.repositories.bookings import transaction
from app.schemas.attendance import ManagerBooking, Review, ReviewInput, ReviewPatch
from app.schemas.auth import Profile, Role
from app.schemas.bookings import Id
from app.services import attendance

router = APIRouter(tags=["Посещаемость и отзывы"], responses={
    401: {"description": "Требуется вход"}, 403: {"description": "Недостаточно прав"},
    404: {"description": "Запись или отзыв не найдены"},
    409: {"description": "Действие недоступно"}, 503: {"description": "База данных недоступна"},
})
Manager = Annotated[Profile, Depends(require_roles(Role.MANAGER))]


@router.get("/bookings", summary="Записи выбранного клиента для менеджера")
def bookings(client_id: Id, manager: Manager, engine: Database) -> list[ManagerBooking]:
    with transaction(engine, write=False) as db:
        return [ManagerBooking.model_validate(r) for r in db.history(db.t.booking, client_id)]


@router.put("/bookings/{booking_id}/attendance", summary="Подтвердить посещение занятия")
def mark(booking_id: Id, manager: Manager, engine: Database,
         outcome: Literal["attended", "no_show"] = "attended") -> ManagerBooking:
    return attendance.mark(engine, booking_id, manager.user_id, outcome)


@router.post("/me/bookings/{booking_id}/reviews", status_code=201, summary="Оценить посещённое занятие")
def create(booking_id: Id, data: ReviewInput, client: Client, engine: Database) -> Review:
    return attendance.add_review(engine, client.user_id, booking_id, data)


@router.get("/me/reviews", summary="Мои отзывы")
def history(client: Client, engine: Database) -> list[Review]:
    reviews = review_table(engine)
    with transaction(engine, write=False) as db:
        return [Review.model_validate(r) for r in owned_reviews(db, reviews, client.user_id)]


@router.patch("/me/reviews/{review_id}", summary="Изменить свой отзыв")
def update(review_id: Id, data: ReviewPatch, client: Client, engine: Database) -> Review:
    return attendance.edit_review(engine, client.user_id, review_id, data)


@router.delete("/me/reviews/{review_id}", status_code=204, summary="Удалить свой отзыв")
def delete(review_id: Id, client: Client, engine: Database) -> None:
    attendance.edit_review(engine, client.user_id, review_id, None)
