from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy import func, select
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
    schedule_fields = {"hall_id", "start_at", "duration_min", "trainer_id", "schedule_id"}
    if not hall.is_available and (key is None or changes.keys() & schedule_fields):
        raise HTTPException(409, "Нельзя назначить тренировку в закрытый зал")
    if key is not None and changes.keys() - {"title", "description", "photo_url"}:
        if store.linked("CLASS_SESSION", key, active=True):
            raise HTTPException(409, "Есть записи на занятие")
    for other in store.candidates(fields, end, key):
        if other.start_at + timedelta(minutes=other.duration_min) > start:
            raise HTTPException(409, "Зал или тренер уже занят")


def _notify_hall_clients(store: Store, hall: RowMapping) -> None:
    engine = store.conn.engine
    bookings = table(engine, "BOOKING")
    sessions = table(engine, "CLASS_SESSION")
    workflow = table(engine, "BOOKING_WORKFLOW")
    notifications = table(engine, "NOTIFICATION")
    session_id = func.coalesce(workflow.c.proposed_session_id, bookings.c.session_id)
    current_time = club_now()
    rows = store.conn.execute(select(
        bookings.c.booking_id, bookings.c.user_id, sessions.c.title,
        sessions.c.start_at,
    ).select_from(
        bookings.outerjoin(workflow, workflow.c.booking_id == bookings.c.booking_id)
        .join(sessions, sessions.c.session_id == session_id)
    ).where(
        sessions.c.hall_id == hall.hall_id,
        sessions.c.start_at > current_time,
        func.coalesce(workflow.c.status, bookings.c.status).in_(
            ("pending", "confirmed", "reschedule_offered"),
        ),
    )).mappings()
    for row in rows:
        status = "снова доступен" if hall.is_available else "временно закрыт"
        reason = "" if hall.is_available else (
            f" Причина: {hall.unavailable_reason}." if hall.unavailable_reason else ""
        )
        store.conn.execute(notifications.insert().values(
            user_id=row.user_id,
            category="schedule",
            title="Изменение доступности зала",
            message=(
                f"Зал «{hall.name}» {status}.{reason} "
                f"Занятие «{row.title}» запланировано на {row.start_at:%d.%m.%Y %H:%M}."
            ),
            booking_id=row.booking_id,
            membership_request_id=None,
            created_at=current_time,
            read_at=None,
            dedupe_key=(
                f"hall:{hall.hall_id}:{int(hall.is_available)}:{row.booking_id}:"
                f"{current_time.isoformat()}"
            ),
        ))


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
            elif name == "HALL":
                if key is not None and "capacity" in changes:
                    if store.hall_limit(key) > changes["capacity"]:
                        raise HTTPException(409, "Вместимость меньше числа записей")
                available = changes.get(
                    "is_available", old.is_available if old is not None else True,
                )
                reason = changes.get(
                    "unavailable_reason",
                    old.unavailable_reason if old is not None else None,
                )
                if not available and not reason:
                    raise HTTPException(422, "Укажите причину временного закрытия зала")
                if available and "unavailable_reason" not in changes:
                    changes["unavailable_reason"] = None
            elif name == "TRAINER" and "user_id" in changes:
                user_id = changes["user_id"]
                if old is not None and old.user_id != user_id:
                    raise HTTPException(409, "Нельзя сменить владельца профиля тренера")
                if old is None:
                    required(store.get("USERS", user_id))
                    if store.trainer_exists(user_id):
                        raise HTTPException(409, "Тренер уже существует")
            elif name == "SCHEDULE" and key is None:
                changes["created_at"] = club_now()
            saved = store.save(name, key, changes)
            if (
                name == "HALL"
                and old is not None
                and old.is_available != saved.is_available
            ):
                _notify_hall_clients(store, saved)
            return saved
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
    user = read(engine, "USERS", data.user_id)
    if str(user.role).casefold() != "client":
        raise HTTPException(409, "Записать можно только клиента")
    request = Reservation(session_id=data.session_id, client_membership_id=data.client_membership_id)
    result = bookings.reserve(engine, data.user_id, request)
    return ManagerBooking(user_id=data.user_id, **result.model_dump())


def remove_booking(engine: Engine, key: int) -> None:
    """Удаляет запись с зависимыми строками; за предстоящее занятие возвращает посещение."""
    from datetime import datetime
    from sqlalchemy import text
    from app.core.clock import club_now
    args = {"id": key}
    with engine.begin() as conn:
        row = conn.execute(text(
            "SELECT b.client_membership_id AS card, b.status, b.attendance, s.start_at "
            "FROM BOOKING b JOIN CLASS_SESSION s ON s.session_id = b.session_id "
            "WHERE b.booking_id = :id"), args).mappings().one_or_none()
        if row is None:
            raise HTTPException(404, "Запись не найдена")
        start = datetime.fromisoformat(str(row["start_at"])).replace(tzinfo=None)
        if (row["status"] == "confirmed" and row["attendance"] == "pending"
                and start > club_now().replace(tzinfo=None)):
            conn.execute(text("UPDATE CLIENT_MEMBERSHIP SET remaining_visits = remaining_visits + 1 "
                              "WHERE client_membership_id = :card"), {"card": row["card"]})
        for name in ("REVIEW", "BOOKING_HISTORY", "NOTIFICATION", "BOOKING_WORKFLOW", "BOOKING"):
            conn.execute(text(f"DELETE FROM {name} WHERE booking_id = :id"), args)
