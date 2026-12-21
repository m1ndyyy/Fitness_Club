from collections import OrderedDict
from datetime import timedelta
from functools import lru_cache
from threading import Lock
from time import monotonic

from fastapi import HTTPException

from sqlalchemy.engine import Engine

from app.core.clock import club_now
from app.repositories.bookings import transaction
from app.schemas.bookings import Booking, ClientMembership, Reservation


class PurchaseCache:
    """Ограниченная память повторов для учебного однопроцессного сервера."""

    def __init__(self) -> None:
        self.lock = Lock()
        self.entries: OrderedDict[tuple[int, str | int], tuple[float, ClientMembership]] = OrderedDict()


_cache_lock = Lock()


@lru_cache(maxsize=64)
def _cache(engine: Engine, bucket: int) -> PurchaseCache:
    return PurchaseCache()


def purchase(engine: Engine, owner: int, plan_id: int, key: str | None = None) -> ClientMembership:
    with _cache_lock:
        cache = _cache(engine, owner % 16)
    operation = (owner, key if key is not None else plan_id)
    with cache.lock:
        cached = cache.entries.get(operation)
        if cached and cached[0] > monotonic():
            result = cached[1]
            if result.membership_id != plan_id:
                raise HTTPException(409, "Ключ покупки уже использован для другого тарифа")
            return result
        result = _issue(engine, owner, plan_id)
        cache.entries[operation] = (monotonic() + (86400 if key else 5), result)
        cache.entries.move_to_end(operation)
        if len(cache.entries) > 1024:
            cache.entries.popitem(last=False)
        return result


def _issue(engine: Engine, owner: int, plan_id: int) -> ClientMembership:
    with transaction(engine) as db:
        plan = db.get(db.t.plan, plan_id)
        if plan is None:
            raise HTTPException(404, "Тариф не найден")
        if plan.duration_days <= 0 or plan.visit_count <= 0:
            raise HTTPException(409, "Тариф недоступен")
        if plan.price > 0:
            raise HTTPException(
                409, "Платный абонемент оформляется по заявке после подтверждения оплаты клубом",
            )
        today = club_now().date()
        row = db.insert(db.t.card, dict(
            membership_id=plan_id, user_id=owner, start_date=today,
            end_date=today + timedelta(days=plan.duration_days - 1),
            remaining_visits=plan.visit_count, status="active",
        ))
        return ClientMembership.model_validate(row)


def reserve(engine: Engine, owner: int, data: Reservation) -> Booking:
    with transaction(engine) as db:
        session = db.get(db.t.session, data.session_id, lock=True)
        card = db.get(db.t.card, data.client_membership_id, owner, lock=True)
        if session is None or card is None:
            raise HTTPException(404, "Занятие или абонемент не найден")
        if not db.membership_paid(card):
            raise HTTPException(409, "Сначала оплатите абонемент и дождитесь подтверждения клуба")
        now = club_now()
        if session.start_at <= now:
            raise HTTPException(409, "Занятие уже началось")
        if (card.status != "active" or card.remaining_visits <= 0
                or not card.start_date <= now.date() <= session.start_at.date() <= card.end_date):
            raise HTTPException(409, "Абонемент не подходит для записи")
        occupied, duplicate = db.occupancy(data.session_id, owner)
        if duplicate:
            raise HTTPException(409, "Вы уже записаны")
        hall = db.get(db.t.hall, session.hall_id, lock=True)
        if hall is None or not hall.is_available or occupied >= hall.capacity:
            raise HTTPException(409, "Свободных мест нет")
        db.change_balance(data.client_membership_id, -1)
        row = db.book(dict(
            **data.model_dump(), user_id=owner, booking_date=now,
            status="confirmed", attendance="pending", marked_by=None,
        ))
        return Booking.model_validate(row)


def cancel(engine: Engine, owner: int, key: int) -> None:
    with transaction(engine) as db:
        initial = db.get(db.t.booking, key, owner)
        if initial is None:
            raise HTTPException(404, "Запись не найдена")
        session = db.get(db.t.session, initial.session_id, lock=True)
        card = db.get(db.t.card, initial.client_membership_id, owner, lock=True)
        booking = db.get(db.t.booking, key, owner, lock=True)
        if (session is None or card is None or booking is None
                or booking.session_id != initial.session_id
                or booking.client_membership_id != initial.client_membership_id):
            raise HTTPException(409, "Запись изменилась")
        if booking.status == "cancelled":
            return
        if booking.status != "confirmed" or booking.attendance != "pending" or session.start_at <= club_now():
            raise HTTPException(409, "Отмена недоступна")
        db.cancel(key)
        db.change_balance(booking.client_membership_id, 1)
