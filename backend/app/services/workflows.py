from collections.abc import Iterator
from contextlib import contextmanager
from datetime import timedelta
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import MetaData, Table, func, select, update
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.exc import SQLAlchemyError

from app.core.clock import club_now
from app.repositories.bookings import transaction
from app.repositories.workflows import tables
from app.schemas.bookings import Reservation
from app.schemas.workflows import (
    BookingDecision,
    MembershipRequestApproval,
    MembershipRequestDecision,
    RescheduleOffer,
    RescheduleResponse,
)


def _base_tables(engine: Engine) -> tuple[Table, Table, Table]:
    metadata = MetaData()
    return tuple(
        Table(name, metadata, autoload_with=engine, resolve_fks=False)
        for name in ("USERS", "MEMBERSHIP", "PAYMENT")
    )


@contextmanager
def _write(engine: Engine) -> Iterator[Connection]:
    with engine.begin() as connection:
        if engine.dialect.name == "sqlite":
            connection.exec_driver_sql("BEGIN IMMEDIATE")
        elif engine.dialect.name not in {"postgresql", "mysql", "mariadb", "mssql"}:
            raise SQLAlchemyError("Нет стратегии блокировки")
        yield connection


def _notify(
    connection,
    notification: Table,
    user_id: int,
    category: str,
    title: str,
    message: str,
    booking_id: int | None = None,
    membership_request_id: int | None = None,
    dedupe_key: str | None = None,
) -> None:
    connection.execute(notification.insert().values(
        user_id=user_id,
        category=category,
        title=title,
        message=message,
        booking_id=booking_id,
        membership_request_id=membership_request_id,
        created_at=club_now(),
        read_at=None,
        dedupe_key=dedupe_key,
    ))


def _notify_staff(connection, notification: Table, category: str, title: str,
                  message: str, booking_id: int | None = None,
                  membership_request_id: int | None = None) -> None:
    users = Table("USERS", MetaData(), autoload_with=connection, resolve_fks=False)
    recipients = connection.execute(select(users.c.user_id).where(
        func.lower(users.c.role).in_(("admin", "manager"))
    )).scalars()
    for user_id in recipients:
        _notify(
            connection, notification, user_id, category, title, message,
            booking_id, membership_request_id,
        )


def _history(connection, history: Table, booking_id: int, actor_id: int | None,
             old_status: str | None, new_status: str, details: str | None = None) -> None:
    connection.execute(history.insert().values(
        booking_id=booking_id,
        actor_id=actor_id,
        old_status=old_status,
        new_status=new_status,
        details=details,
        created_at=club_now(),
    ))


def request_booking(engine: Engine, owner: int, data: Reservation) -> dict:
    workflow, history, _, notification = tables(engine)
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
        booking = db.book(dict(
            **data.model_dump(), user_id=owner, booking_date=now,
            status="confirmed", attendance="pending", marked_by=None,
        ))
        existing = db.conn.execute(select(workflow.c.booking_id).where(
            workflow.c.booking_id == booking.booking_id
        )).scalar_one_or_none()
        if existing is None:
            db.conn.execute(workflow.insert().values(
                booking_id=booking.booking_id,
                status="pending",
                reason=None,
                original_session_id=None,
                previous_status=None,
                updated_at=now,
            ))
        else:
            db.conn.execute(workflow.update().where(
                workflow.c.booking_id == booking.booking_id
            ).values(
                status="pending", reason=None, original_session_id=None,
                previous_status=None, updated_at=now,
            ))
        _history(db.conn, history, booking.booking_id, owner, None, "pending")
        _notify_staff(
            db.conn, notification, "booking", "Новая заявка на тренировку",
            f"Клиент #{owner} отправил заявку на занятие #{data.session_id}.",
            booking.booking_id,
        )
        return dict(booking) | {"workflow_status": "pending", "reason": None}


def approve_booking(engine: Engine, actor_id: int, booking_id: int) -> dict:
    workflow, history, _, notification = tables(engine)
    with transaction(engine) as db:
        booking = db.get(db.t.booking, booking_id, lock=True)
        state = db.conn.execute(select(workflow).where(
            workflow.c.booking_id == booking_id
        ).with_for_update().with_hint(
            workflow, "WITH (UPDLOCK, HOLDLOCK)", "mssql",
        )).mappings().one_or_none()
        if booking is None or state is None:
            raise HTTPException(404, "Заявка на запись не найдена")
        if state.status != "pending":
            raise HTTPException(409, "Заявка уже обработана")
        session = db.get(db.t.session, booking.session_id, lock=True)
        card = db.get(db.t.card, booking.client_membership_id, booking.user_id, lock=True)
        if session is None or card is None:
            raise HTTPException(409, "Занятие или абонемент больше недоступны")
        if not db.membership_paid(card):
            raise HTTPException(409, "Абонемент ещё не оплачен")
        now = club_now()
        if session.start_at <= now or (
            card.status != "active" or card.remaining_visits <= 0
            or not card.start_date <= now.date() <= session.start_at.date() <= card.end_date
        ):
            raise HTTPException(409, "Абонемент не действует на дату занятия")
        occupied, _ = db.occupancy(session.session_id, -1)
        hall = db.get(db.t.hall, session.hall_id, lock=True)
        if hall is None or not hall.is_available or occupied > hall.capacity:
            raise HTTPException(409, "В зале больше нет свободных мест")
        db.change_balance(booking.client_membership_id, -1)
        db.conn.execute(workflow.update().where(
            workflow.c.booking_id == booking_id
        ).values(status="confirmed", reason=None, updated_at=now))
        _history(db.conn, history, booking_id, actor_id, "pending", "confirmed")
        _notify(
            db.conn, notification, booking.user_id, "booking",
            "Запись подтверждена", f"Ваша запись на занятие #{session.session_id} подтверждена.",
            booking_id,
        )
        return dict(booking) | {"workflow_status": "confirmed"}


def reject_booking(engine: Engine, actor_id: int, booking_id: int,
                   data: BookingDecision) -> None:
    workflow, history, _, notification = tables(engine)
    with transaction(engine) as db:
        booking = db.get(db.t.booking, booking_id, lock=True)
        state = db.conn.execute(select(workflow).where(
            workflow.c.booking_id == booking_id
        ).with_for_update().with_hint(
            workflow, "WITH (UPDLOCK, HOLDLOCK)", "mssql",
        )).mappings().one_or_none()
        if booking is None or state is None:
            raise HTTPException(404, "Заявка на запись не найдена")
        if state.status != "pending":
            raise HTTPException(409, "Отклонить можно только ожидающую заявку")
        db.cancel(booking_id)
        db.conn.execute(workflow.update().where(
            workflow.c.booking_id == booking_id
        ).values(status="rejected", reason=data.reason, updated_at=club_now()))
        _history(db.conn, history, booking_id, actor_id, "pending", "rejected", data.reason)
        _notify(
            db.conn, notification, booking.user_id, "booking",
            "Заявка отклонена", data.reason or "Администратор не подтвердил запись.",
            booking_id,
        )


def cancel_booking_request(engine: Engine, owner: int, booking_id: int) -> None:
    workflow, history, _, notification = tables(engine)
    with transaction(engine) as db:
        booking = db.get(db.t.booking, booking_id, owner, lock=True)
        state = db.conn.execute(select(workflow).where(
            workflow.c.booking_id == booking_id
        ).with_for_update().with_hint(
            workflow, "WITH (UPDLOCK, HOLDLOCK)", "mssql",
        )).mappings().one_or_none()
        if booking is None or state is None:
            raise HTTPException(404, "Заявка не найдена")
        if state.status not in {"pending", "confirmed", "reschedule_offered"}:
            raise HTTPException(409, "Эту запись уже нельзя отменить")
        session = db.get(db.t.session, booking.session_id, lock=True)
        if session is None or session.start_at <= club_now():
            raise HTTPException(409, "Отмена доступна только до начала тренировки")
        effective = state.previous_status if state.status == "reschedule_offered" else state.status
        db.cancel(booking_id)
        if effective == "confirmed":
            db.change_balance(booking.client_membership_id, 1)
        db.conn.execute(workflow.update().where(
            workflow.c.booking_id == booking_id
        ).values(status="cancelled", reason=None, updated_at=club_now()))
        _history(db.conn, history, booking_id, owner, state.status, "cancelled")
        _notify_staff(
            db.conn, notification, "booking", "Клиент отменил запись",
            f"Клиент #{owner} отменил запись #{booking_id}.", booking_id,
        )


def staff_cancel_booking(engine: Engine, actor_id: int, booking_id: int,
                         data: BookingDecision) -> None:
    workflow, history, _, notification = tables(engine)
    with transaction(engine) as db:
        booking = db.get(db.t.booking, booking_id, lock=True)
        state = db.conn.execute(select(workflow).where(
            workflow.c.booking_id == booking_id
        ).with_for_update().with_hint(
            workflow, "WITH (UPDLOCK, HOLDLOCK)", "mssql",
        )).mappings().one_or_none()
        if booking is None or state is None:
            raise HTTPException(404, "Запись не найдена")
        if state.status not in {"pending", "confirmed", "reschedule_offered"}:
            raise HTTPException(409, "Запись уже отменена или завершена")
        session = db.get(db.t.session, booking.session_id, lock=True)
        if session is None or session.start_at <= club_now():
            raise HTTPException(409, "Отменить можно только предстоящую тренировку")
        previous = state.previous_status if state.status == "reschedule_offered" else state.status
        db.cancel(booking_id)
        if previous == "confirmed":
            db.change_balance(booking.client_membership_id, 1)
        db.conn.execute(workflow.update().where(
            workflow.c.booking_id == booking_id
        ).values(status="cancelled", reason=data.reason, updated_at=club_now()))
        _history(db.conn, history, booking_id, actor_id, state.status, "cancelled", data.reason)
        _notify(
            db.conn, notification, booking.user_id, "booking",
            "Запись отменена клубом",
            data.reason or "Администратор отменил вашу запись.",
            booking_id,
        )


def offer_reschedule(engine: Engine, actor_id: int, booking_id: int,
                     data: RescheduleOffer) -> None:
    workflow, history, _, notification = tables(engine)
    with transaction(engine) as db:
        booking = db.get(db.t.booking, booking_id, lock=True)
        state = db.conn.execute(select(workflow).where(
            workflow.c.booking_id == booking_id
        ).with_for_update().with_hint(
            workflow, "WITH (UPDLOCK, HOLDLOCK)", "mssql",
        )).mappings().one_or_none()
        if booking is None or state is None:
            raise HTTPException(404, "Запись не найдена")
        if state.status not in {"pending", "confirmed"}:
            raise HTTPException(409, "Перенести можно только ожидающую или подтверждённую запись")
        target = db.get(db.t.session, data.session_id, lock=True)
        card = db.get(db.t.card, booking.client_membership_id, booking.user_id, lock=True)
        if target is None or target.start_at <= club_now() or card is None:
            raise HTTPException(409, "Новое занятие или абонемент недоступны")
        if not card.start_date <= target.start_at.date() <= card.end_date:
            raise HTTPException(409, "Абонемент не действует на дату нового занятия")
        occupied, duplicate = db.occupancy(target.session_id, booking.user_id)
        if target.session_id == booking.session_id or duplicate:
            raise HTTPException(409, "Выберите другое занятие, на которое клиент ещё не записан")
        previous_booking = db.conn.scalar(select(func.count()).where(
            db.t.booking.c.user_id == booking.user_id,
            db.t.booking.c.session_id == target.session_id,
            db.t.booking.c.booking_id != booking_id,
        ))
        if previous_booking:
            raise HTTPException(409, "Клиент уже записывался на это занятие ранее")
        hall = db.get(db.t.hall, target.hall_id, lock=True)
        if hall is None or not hall.is_available:
            raise HTTPException(409, "Зал временно закрыт")
        if occupied >= hall.capacity:
            raise HTTPException(409, "На новом занятии нет свободных мест")
        old_status = state.status
        db.conn.execute(workflow.update().where(
            workflow.c.booking_id == booking_id
        ).values(
            status="reschedule_offered",
            reason=data.reason,
            original_session_id=booking.session_id,
            proposed_session_id=target.session_id,
            previous_status=old_status,
            updated_at=club_now(),
        ))
        _history(db.conn, history, booking_id, actor_id, old_status,
                 "reschedule_offered", data.reason)
        _notify(
            db.conn, notification, booking.user_id, "booking",
            "Предложено новое время", data.reason or f"Предложено занятие #{target.session_id}.",
            booking_id,
        )


def respond_reschedule(engine: Engine, owner: int, booking_id: int,
                       data: RescheduleResponse) -> None:
    workflow, history, _, notification = tables(engine)
    with transaction(engine) as db:
        booking = db.get(db.t.booking, booking_id, owner, lock=True)
        state = db.conn.execute(select(workflow).where(
            workflow.c.booking_id == booking_id
        ).with_for_update()).mappings().one_or_none()
        if booking is None or state is None:
            raise HTTPException(404, "Предложение о переносе не найдено")
        if state.status != "reschedule_offered" or state.previous_status is None:
            raise HTTPException(409, "Нет ожидающего ответа на перенос")
        if not data.accept:
            next_status = state.previous_status
            details = "Клиент отказался от предложенного времени"
        else:
            target = db.get(db.t.session, state.proposed_session_id, lock=True)
            hall = db.get(db.t.hall, target.hall_id, lock=True) if target else None
            if target is None or target.start_at <= club_now():
                raise HTTPException(409, "Предложенное занятие больше недоступно")
            if hall is None or not hall.is_available:
                raise HTTPException(409, "Предложенный зал временно закрыт")
            next_status = state.previous_status
            db.conn.execute(db.t.booking.update().where(
                db.t.booking.c.booking_id == booking_id
            ).values(session_id=state.proposed_session_id))
            details = "Клиент принял предложенное время"
        db.conn.execute(workflow.update().where(
            workflow.c.booking_id == booking_id
        ).values(
            status=next_status, reason=None, original_session_id=None,
            proposed_session_id=None, previous_status=None, updated_at=club_now(),
        ))
        _history(db.conn, history, booking_id, owner,
                 "reschedule_offered", next_status, details)
        _notify_staff(
            db.conn, notification, "booking", "Ответ на перенос",
            f"Клиент #{owner} {'принял' if data.accept else 'отклонил'} перенос записи #{booking_id}.",
            booking_id,
        )


def request_membership(engine: Engine, owner: int, membership_id: int) -> dict:
    _, _, requests, notification = tables(engine)
    plans = Table("MEMBERSHIP", MetaData(), autoload_with=engine, resolve_fks=False)
    with _write(engine) as connection:
        plan = connection.execute(select(plans).where(
            plans.c.membership_id == membership_id
        )).mappings().one_or_none()
        if plan is None:
            raise HTTPException(404, "Тариф не найден")
        if plan.visit_count <= 0 or plan.duration_days <= 0:
            raise HTTPException(409, "Тариф недоступен")
        duplicate = connection.execute(select(requests.c.request_id).where(
            requests.c.user_id == owner,
            requests.c.membership_id == membership_id,
            requests.c.status == "pending",
        )).scalar_one_or_none()
        if duplicate is not None:
            raise HTTPException(409, "Заявка на этот тариф уже отправлена")
        now = club_now()
        result = connection.execute(requests.insert().values(
            user_id=owner, membership_id=membership_id, status="pending",
            reason=None, client_membership_id=None, created_at=now, updated_at=now,
        ))
        request_id = result.inserted_primary_key[0]
        _notify_staff(
            connection, notification, "membership", "Заявка на абонемент",
            f"Клиент #{owner} запросил тариф «{plan.name}».",
            membership_request_id=request_id,
        )
        return {"request_id": request_id, "user_id": owner,
                "membership_id": membership_id, "status": "pending",
                "reason": None, "client_membership_id": None, "created_at": now}


def approve_membership_request(engine: Engine, actor_id: int, request_id: int,
                               data: MembershipRequestApproval) -> dict:
    _, _, requests, notification = tables(engine)
    users, plans, payments = _base_tables(engine)
    with _write(engine) as connection:
        request = connection.execute(select(requests).where(
            requests.c.request_id == request_id
        ).with_for_update().with_hint(
            requests, "WITH (UPDLOCK, HOLDLOCK)", "mssql",
        )).mappings().one_or_none()
        if request is None:
            raise HTTPException(404, "Заявка на абонемент не найдена")
        if request.status != "pending":
            raise HTTPException(409, "Заявка уже обработана")
        user = connection.execute(select(users).where(
            users.c.user_id == request.user_id, func.lower(users.c.role) == "client"
        )).mappings().one_or_none()
        plan = connection.execute(select(plans).where(
            plans.c.membership_id == request.membership_id
        )).mappings().one_or_none()
        if user is None or plan is None:
            raise HTTPException(409, "Клиент или тариф больше недоступны")
        now = club_now()
        start = now.date()
        card_table = Table(
            "CLIENT_MEMBERSHIP", MetaData(), autoload_with=engine, resolve_fks=False
        )
        result = connection.execute(card_table.insert().values(
            user_id=request.user_id,
            membership_id=request.membership_id,
            start_date=start,
            end_date=start + timedelta(days=plan.duration_days - 1),
            remaining_visits=plan.visit_count,
            status="active",
        ))
        card_id = result.inserted_primary_key[0]
        if Decimal(plan.price) > 0:
            connection.execute(payments.insert().values(
                user_id=request.user_id,
                client_membership_id=card_id,
                amount=plan.price,
                payment_date=now,
                method=data.method,
                status="paid",
                reference=data.reference,
            ))
        connection.execute(requests.update().where(
            requests.c.request_id == request_id
        ).values(
            status="approved", reason=None, client_membership_id=card_id,
            updated_at=now,
        ))
        _notify(
            connection, notification, request.user_id, "membership",
            "Абонемент оформлен",
            f"Тариф «{plan.name}» оформлен и оплачен в клубе. Доступно посещений: {plan.visit_count}.",
            membership_request_id=request_id,
        )
        return {"request_id": request_id, "client_membership_id": card_id,
                "status": "approved"}


def reject_membership_request(engine: Engine, actor_id: int, request_id: int,
                              data: MembershipRequestDecision) -> None:
    _, _, requests, notification = tables(engine)
    with _write(engine) as connection:
        request = connection.execute(select(requests).where(
            requests.c.request_id == request_id
        ).with_for_update().with_hint(
            requests, "WITH (UPDLOCK, HOLDLOCK)", "mssql",
        )).mappings().one_or_none()
        if request is None:
            raise HTTPException(404, "Заявка на абонемент не найдена")
        if request.status != "pending":
            raise HTTPException(409, "Заявка уже обработана")
        connection.execute(requests.update().where(
            requests.c.request_id == request_id
        ).values(status="rejected", reason=data.reason, updated_at=club_now()))
        _notify(
            connection, notification, request.user_id, "membership",
            "Заявка на абонемент отклонена",
            data.reason or "Администратор не подтвердил оформление тарифа.",
            membership_request_id=request_id,
        )


def mark_notification_read(engine: Engine, user_id: int, notification_id: int) -> None:
    _, _, _, notification = tables(engine)
    with _write(engine) as connection:
        result = connection.execute(update(notification).where(
            notification.c.notification_id == notification_id,
            notification.c.user_id == user_id,
            notification.c.read_at.is_(None),
        ).values(read_at=club_now()))
        if result.rowcount == 0:
            exists = connection.scalar(select(notification.c.notification_id).where(
                notification.c.notification_id == notification_id,
                notification.c.user_id == user_id,
            ))
            if exists is None:
                raise HTTPException(404, "Уведомление не найдено")


def refresh_automatic_notifications(engine: Engine, user_id: int) -> None:
    workflow, _, _, notification = tables(engine)
    metadata = MetaData()
    booking = Table("BOOKING", metadata, autoload_with=engine, resolve_fks=False)
    session = Table("CLASS_SESSION", metadata, autoload_with=engine, resolve_fks=False)
    hall = Table("HALL", metadata, autoload_with=engine, resolve_fks=False)
    card = Table("CLIENT_MEMBERSHIP", metadata, autoload_with=engine, resolve_fks=False)
    plan = Table("MEMBERSHIP", metadata, autoload_with=engine, resolve_fks=False)
    now = club_now()
    today = now.date()
    with _write(engine) as connection:
        upcoming = connection.execute(select(
            booking.c.booking_id, session.c.title, session.c.start_at, hall.c.name,
        ).select_from(
            booking.join(workflow, workflow.c.booking_id == booking.c.booking_id)
            .join(session, session.c.session_id == booking.c.session_id)
            .join(hall, hall.c.hall_id == session.c.hall_id)
        ).where(
            booking.c.user_id == user_id,
            workflow.c.status == "confirmed",
            session.c.start_at > now,
            session.c.start_at <= now + timedelta(hours=24),
        )).mappings()
        for item in upcoming:
            dedupe_key = f"workout:{item.booking_id}:{item.start_at.isoformat()}"
            exists = connection.scalar(select(notification.c.notification_id).where(
                notification.c.dedupe_key == dedupe_key,
            ).with_for_update().with_hint(
                notification, "WITH (UPDLOCK, HOLDLOCK)", "mssql",
            ))
            if exists is None:
                _notify(
                    connection, notification, user_id, "reminder",
                    "Предстоящая тренировка",
                    f"В ближайшие 24 часа: «{item.title}», "
                    f"{item.start_at:%d.%m.%Y %H:%M}, зал «{item.name}».",
                    item.booking_id,
                    dedupe_key=dedupe_key,
                )

        expiring = connection.execute(select(
            card.c.client_membership_id, card.c.end_date, plan.c.name,
        ).select_from(
            card.join(plan, plan.c.membership_id == card.c.membership_id)
        ).where(
            card.c.user_id == user_id,
            card.c.status == "active",
            card.c.remaining_visits > 0,
            card.c.end_date >= today,
            card.c.end_date <= today + timedelta(days=3),
        )).mappings()
        for item in expiring:
            dedupe_key = f"membership-expiry:{item.client_membership_id}:{item.end_date}"
            exists = connection.scalar(select(notification.c.notification_id).where(
                notification.c.dedupe_key == dedupe_key,
            ).with_for_update().with_hint(
                notification, "WITH (UPDLOCK, HOLDLOCK)", "mssql",
            ))
            if exists is None:
                _notify(
                    connection, notification, user_id, "reminder",
                    "Скоро истекает абонемент",
                    f"Абонемент «{item.name}» действует до {item.end_date:%d.%m.%Y}.",
                    dedupe_key=dedupe_key,
                )
