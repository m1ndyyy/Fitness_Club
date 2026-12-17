from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy.engine import Engine, RowMapping
from sqlalchemy.exc import IntegrityError

from app.core.clock import club_now
from app.repositories.admin import Store, table, write
from app.services import bookings
from app.schemas.bookings import Reservation
from app.schemas.admin import AdminReservation
from app.schemas.attendance import ManagerBooking


def required(row: RowMapping | None) -> RowMapping:
    if row is None:
        raise HTTPException(404, "Объект не найден")
    return row


def read(engine: Engine, name: str, key: int) -> RowMapping:
    table(engine, name)
    with engine.connect() as conn:
        return required(Store(conn).get(name, key, lock=False))


def validate_session(store: Store, fields: dict, key: int | None, changes: dict) -> None:
    start = fields["start_at"]
    try:
        end = start + timedelta(minutes=fields["duration_min"])
    except OverflowError:
        raise HTTPException(422, "Недопустимая дата окончания") from None
    if start <= club_now():
        raise HTTPException(409, "Занятие должно быть в будущем")
    required(store.get("SCHEDULE", fields["schedule_id"]))
    required(store.get("CLASS_TYPE", fields["type_id"]))
    required(store.get("TRAINER", fields["trainer_id"]))
    hall = required(store.get("HALL", fields["hall_id"]))
    if fields["capacity"] > hall.capacity:
        raise HTTPException(409, "Превышена вместимость зала")
    if key is not None:
        count = store.linked("CLASS_SESSION", key, active=True)
        if count > fields["capacity"]:
            raise HTTPException(409, "Уже занято больше мест")
        if count and changes.keys() - {"capacity", "title"}:
            raise HTTPException(409, "Есть записи на занятие")
    for other in store.candidates(fields, end, key):
        if other.start_at + timedelta(minutes=other.duration_min) > start:
            raise HTTPException(409, "Зал или тренер уже занят")


def save(engine: Engine, name: str, changes: dict, key: int | None = None) -> RowMapping:
    if not changes:
        raise HTTPException(422, "Укажите изменяемые поля")
    try:
        with write(engine, name) as store:
            old = required(store.get(name, key)) if key is not None else None
            if name == "CLASS_SESSION":
                if old is not None and old.start_at <= club_now():
                    raise HTTPException(409, "Занятие уже началось")
                modified = {k: v for k, v in changes.items() if old is None or old[k] != v}
                validate_session(store, dict(old or {}) | changes, key, modified)
            elif name == "HALL" and key and "capacity" in changes:
                if store.hall_limit(key) > changes["capacity"]:
                    raise HTTPException(409, "Вместимость меньше лимита занятия")
            elif name == "TRAINER" and "user_id" in changes:
                user_id = changes["user_id"]
                if old is not None and old.user_id != user_id:
                    raise HTTPException(409, "Нельзя сменить владельца профиля тренера")
                if old is None:
                    required(store.get("USER", user_id))
                    if store.trainer_exists(user_id):
                        raise HTTPException(409, "Тренер уже существует")
            elif name == "SCHEDULE" and key is None:
                changes["created_at"] = club_now()
            return store.save(name, key, changes)
    except IntegrityError:
        raise HTTPException(409, "Конфликт данных") from None


def remove(engine: Engine, name: str, key: int) -> None:
    try:
        with write(engine, name) as store:
            current = required(store.get(name, key))
            if name == "CLASS_SESSION" and current.start_at <= club_now():
                raise HTTPException(409, "Занятие уже началось")
            if store.linked(name, key):
                raise HTTPException(409, "Объект используется")
            store.delete(name, key)
    except IntegrityError:
        raise HTTPException(409, "Объект используется") from None


def reserve(engine: Engine, data: AdminReservation) -> ManagerBooking:
    user = read(engine, "USER", data.user_id)
    if str(user.role).casefold() != "client":
        raise HTTPException(409, "Записать можно только клиента")
    request = Reservation(session_id=data.session_id, client_membership_id=data.client_membership_id)
    result = bookings.reserve(engine, data.user_id, request)
    return ManagerBooking(user_id=data.user_id, **result.model_dump())
