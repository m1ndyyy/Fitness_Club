from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.exc import IntegrityError

from app.api.auth import require_roles
from app.api.routes.bookings import Database
from app.repositories.admin import page
from app.repositories import staff as staff_repository
from app.schemas import admin as models
from app.schemas.attendance import ManagerBooking
from app.schemas.auth import Role
from app.schemas.bookings import Id
from app.schemas.staff import UserCreate, UserPage, UserPatch, UserSummary
from app.services import admin, bookings
from app.services import staff as staff_service

router = APIRouter(prefix="/admin", tags=["Администрирование"],
                   dependencies=[Depends(require_roles(Role.ADMIN))], responses={
    401: {"description": "Требуется вход"}, 403: {"description": "Только для администратора"},
    404: {"description": "Объект не найден"}, 409: {"description": "Конфликт данных"},
    503: {"description": "База данных недоступна"},
})
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0, le=2147483647)]


def register(path: str, name: str, key: str, schema: type[models.Input], label: str) -> None:
    output = models.output_model(schema, key)
    patch = models.patch_model(schema)

    @router.get(path, response_model=list[output], summary=f"{label} — список")
    def listing(engine: Database, limit: Limit = 20, offset: Offset = 0) -> list:
        return page(engine, name, offset, limit)

    @router.get(path + "/{item_id}", response_model=output, summary=f"{label} — карточка")
    def detail(item_id: Id, engine: Database) -> dict:
        return dict(admin.read(engine, name, item_id))

    @router.post(path, response_model=output, status_code=201, summary=f"{label} — создание")
    def create(data: schema, engine: Database) -> dict:
        return dict(admin.save(engine, name, data.model_dump()))

    @router.patch(path + "/{item_id}", response_model=output, summary=f"{label} — изменение")
    def update(item_id: Id, data: patch, engine: Database) -> dict:
        return dict(admin.save(engine, name, data.model_dump(exclude_unset=True), item_id))

    @router.delete(path + "/{item_id}", status_code=204, summary=f"{label} — удаление")
    def delete(item_id: Id, engine: Database) -> None:
        admin.remove(engine, name, item_id)


register("/schedules", "SCHEDULE", "schedule_id", models.Schedule, "Расписания")
register("/sessions", "CLASS_SESSION", "session_id", models.Session, "Занятия")
register("/trainers", "TRAINER", "trainer_id", models.Trainer, "Тренеры")
register("/halls", "HALL", "hall_id", models.Hall, "Залы")
register("/class-types", "CLASS_TYPE", "type_id", models.ClassType, "Типы тренировок")
register("/memberships", "MEMBERSHIP", "membership_id", models.Membership, "Тарифы")


@router.get("/users", response_model=UserPage, summary="Список пользователей")
def users(engine: Database, limit: Limit = 20, offset: Offset = 0) -> UserPage:
    rows, total = staff_repository.list_users(engine, limit, offset)
    return UserPage(items=[
        UserSummary.model_validate(dict(row) | {"role": str(row["role"]).casefold()})
        for row in rows
    ], total=total)


@router.post("/users", response_model=UserSummary, status_code=201, summary="Создать учётную запись")
def create_user(data: UserCreate, engine: Database) -> UserSummary:
    try:
        created = staff_service.create_user(engine, data)
    except IntegrityError:
        raise HTTPException(409, "Логин или электронная почта уже используются") from None
    result = staff_repository.get_user(engine, created["user_id"])
    return UserSummary.model_validate(dict(result) | {"role": str(result["role"]).casefold()})


@router.patch("/users/{user_id}", response_model=UserSummary, summary="Обновить учётную запись")
def update_user(user_id: Id, data: UserPatch, engine: Database) -> UserSummary:
    try:
        staff_service.update_user(engine, user_id, data)
    except IntegrityError:
        raise HTTPException(409, "Электронная почта уже используется") from None
    result = staff_repository.get_user(engine, user_id)
    if result is None:
        raise HTTPException(404, "Пользователь не найден")
    return UserSummary.model_validate(dict(result) | {"role": str(result["role"]).casefold()})


@router.delete("/users/{user_id}", status_code=204, summary="Удалить пользователя")
def delete_user(user_id: Id, engine: Database) -> None:
    staff_service.delete_user(engine, user_id)


@router.get("/bookings", summary="Список записей с фильтрами")
def reservations(engine: Database, client_id: Id | None = None, session_id: Id | None = None,
                 limit: Limit = 20, offset: Offset = 0) -> list[ManagerBooking]:
    rows = page(engine, "BOOKING", offset, limit, client_id, session_id)
    return [ManagerBooking.model_validate(row) for row in rows]


@router.get("/bookings/{booking_id}", summary="Карточка записи")
def reservation(booking_id: Id, engine: Database) -> ManagerBooking:
    return ManagerBooking.model_validate(admin.read(engine, "BOOKING", booking_id))


@router.post("/bookings", status_code=201, summary="Записать клиента")
def reserve(data: models.AdminReservation, engine: Database) -> ManagerBooking:
    return admin.reserve(engine, data)


@router.delete("/bookings/{booking_id}", status_code=204, summary="Удалить запись")
def delete_reservation(booking_id: Id, engine: Database) -> None:
    admin.remove_booking(engine, booking_id)


@router.patch("/bookings/{booking_id}", summary="Отменить запись с возвратом посещения")
def cancel(booking_id: Id, data: models.BookingChange, engine: Database) -> ManagerBooking:
    current = reservation(booking_id, engine)
    bookings.cancel(engine, current.user_id, booking_id)
    return reservation(booking_id, engine)
