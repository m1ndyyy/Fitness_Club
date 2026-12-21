from calendar import monthrange
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.engine import Engine, RowMapping

from app.core.clock import club_now
from app.repositories.admin import table


def _client_filter(users, query: str | None):
    conditions = [func.lower(users.c.role) == "client"]
    if query:
        pattern = "%" + query.strip().casefold() + "%"
        conditions.append(or_(
            func.lower(users.c.full_name).like(pattern),
            func.lower(users.c.login).like(pattern),
            func.lower(users.c.email).like(pattern),
            func.lower(users.c.phone).like(pattern),
        ))
    return conditions


def list_clients(
    engine: Engine, query: str | None, limit: int, offset: int,
) -> tuple[list[RowMapping], int]:
    users = table(engine, "USERS")
    cards = table(engine, "CLIENT_MEMBERSHIP")
    today = club_now().date()
    active_count = select(func.count()).where(
        cards.c.user_id == users.c.user_id,
        cards.c.status == "active",
        cards.c.start_date <= today,
        cards.c.end_date >= today,
        cards.c.remaining_visits > 0,
    ).scalar_subquery()
    filters = _client_filter(users, query)
    statement = select(
        users.c.user_id, users.c.login, users.c.full_name, users.c.email,
        users.c.phone, users.c.role, users.c.created_at,
        active_count.label("active_memberships"),
    ).where(*filters).order_by(users.c.created_at.desc(), users.c.user_id.desc())
    with engine.connect() as connection:
        rows = list(connection.execute(statement.limit(limit).offset(offset)).mappings())
        total = connection.scalar(
            select(func.count()).select_from(users).where(*filters)
        )
    return rows, total or 0


def get_user(engine: Engine, user_id: int) -> RowMapping | None:
    users = table(engine, "USERS")
    trainers = table(engine, "TRAINER")
    statement = select(
        users.c.user_id, users.c.login, users.c.full_name, users.c.email,
        users.c.phone, users.c.role, users.c.created_at, trainers.c.specialization,
    ).select_from(users.outerjoin(trainers, trainers.c.user_id == users.c.user_id)).where(
        users.c.user_id == user_id
    )
    with engine.connect() as connection:
        return connection.execute(statement).mappings().one_or_none()


def list_users(engine: Engine, limit: int, offset: int) -> tuple[list[RowMapping], int]:
    users = table(engine, "USERS")
    trainers = table(engine, "TRAINER")
    statement = select(
        users.c.user_id, users.c.login, users.c.full_name, users.c.email,
        users.c.phone, users.c.role, users.c.created_at,
        trainers.c.specialization,
    ).select_from(users.outerjoin(trainers, trainers.c.user_id == users.c.user_id))
    with engine.connect() as connection:
        rows = list(connection.execute(
            statement.order_by(users.c.user_id).limit(limit).offset(offset)
        ).mappings())
        total = connection.scalar(select(func.count()).select_from(users))
    return rows, total or 0


def get_client(engine: Engine, user_id: int) -> RowMapping | None:
    users = table(engine, "USERS")
    trainers = table(engine, "TRAINER")
    cards = table(engine, "CLIENT_MEMBERSHIP")
    today = club_now().date()
    active_count = select(func.count()).where(
        cards.c.user_id == users.c.user_id,
        cards.c.status == "active",
        cards.c.start_date <= today,
        cards.c.end_date >= today,
        cards.c.remaining_visits > 0,
    ).scalar_subquery()
    statement = select(
        users.c.user_id, users.c.login, users.c.full_name, users.c.email,
        users.c.phone, users.c.role, users.c.created_at, trainers.c.specialization,
        active_count.label("active_memberships"),
    ).select_from(users.outerjoin(trainers, trainers.c.user_id == users.c.user_id)).where(
        users.c.user_id == user_id, func.lower(users.c.role) == "client"
    )
    with engine.connect() as connection:
        return connection.execute(statement).mappings().one_or_none()


def client_detail(engine: Engine, user_id: int) -> tuple[RowMapping | None, list[RowMapping], list[RowMapping]]:
    profile = get_client(engine, user_id)
    if profile is None:
        return None, [], []
    cards = table(engine, "CLIENT_MEMBERSHIP")
    plans = table(engine, "MEMBERSHIP")
    bookings = table(engine, "BOOKING")
    sessions = table(engine, "CLASS_SESSION")
    workflow = table(engine, "BOOKING_WORKFLOW")
    membership_query = select(
        cards.c.client_membership_id, cards.c.membership_id, plans.c.name,
        plans.c.price, cards.c.start_date, cards.c.end_date,
        cards.c.remaining_visits, cards.c.status,
    ).select_from(cards.join(plans, plans.c.membership_id == cards.c.membership_id)).where(
        cards.c.user_id == user_id
    ).order_by(cards.c.end_date.desc(), cards.c.client_membership_id.desc())
    visits_query = select(
        bookings.c.booking_id,
        func.coalesce(workflow.c.proposed_session_id, bookings.c.session_id).label("session_id"),
        sessions.c.title,
        sessions.c.start_at.label("starts_at"), bookings.c.booking_date,
        func.coalesce(workflow.c.status, bookings.c.status).label("status"),
        bookings.c.attendance,
    ).select_from(
        bookings.outerjoin(workflow, workflow.c.booking_id == bookings.c.booking_id)
        .join(
            sessions,
            sessions.c.session_id == func.coalesce(
                workflow.c.proposed_session_id, bookings.c.session_id,
            ),
        )
    ).where(
        bookings.c.user_id == user_id
    ).order_by(sessions.c.start_at.desc(), bookings.c.booking_id.desc())
    with engine.connect() as connection:
        memberships = list(connection.execute(membership_query).mappings())
        visits = list(connection.execute(visits_query).mappings())
    return profile, memberships, visits


def trainers(engine: Engine) -> list[RowMapping]:
    users = table(engine, "USERS")
    trainer_table = table(engine, "TRAINER")
    sessions = table(engine, "CLASS_SESSION")
    booking = table(engine, "BOOKING")
    workflow = table(engine, "BOOKING_WORKFLOW")
    client_counts = select(
        sessions.c.trainer_id,
        func.count(func.distinct(booking.c.user_id)).label("client_count"),
    ).select_from(
        sessions.join(booking, booking.c.session_id == sessions.c.session_id)
        .outerjoin(workflow, workflow.c.booking_id == booking.c.booking_id)
    ).where(
        func.coalesce(workflow.c.status, booking.c.status) == "confirmed"
    ).group_by(sessions.c.trainer_id).subquery()
    statement = select(
        trainer_table.c.trainer_id, trainer_table.c.user_id, users.c.full_name,
        users.c.email, users.c.phone, trainer_table.c.specialization,
        trainer_table.c.experience_years,
        func.coalesce(client_counts.c.client_count, 0).label("client_count"),
    ).select_from(
        trainer_table.join(users, users.c.user_id == trainer_table.c.user_id)
        .outerjoin(client_counts, client_counts.c.trainer_id == trainer_table.c.trainer_id)
    ).order_by(users.c.full_name, trainer_table.c.trainer_id)
    with engine.connect() as connection:
        return list(connection.execute(statement).mappings())


def trainer_clients(engine: Engine, user_id: int) -> list[RowMapping]:
    users = table(engine, "USERS")
    trainer_table = table(engine, "TRAINER")
    sessions = table(engine, "CLASS_SESSION")
    bookings = table(engine, "BOOKING")
    workflow = table(engine, "BOOKING_WORKFLOW")
    statement = select(
        users.c.user_id, users.c.full_name, users.c.email, users.c.phone,
        sessions.c.start_at.label("last_session"),
    ).select_from(
        users.join(bookings, bookings.c.user_id == users.c.user_id)
        .outerjoin(workflow, workflow.c.booking_id == bookings.c.booking_id)
        .join(sessions, sessions.c.session_id == func.coalesce(
            workflow.c.proposed_session_id, bookings.c.session_id,
        ))
        .join(trainer_table, trainer_table.c.trainer_id == sessions.c.trainer_id)
    ).where(
        trainer_table.c.user_id == user_id,
        func.lower(users.c.role) == "client",
        func.coalesce(workflow.c.status, bookings.c.status) == "confirmed",
    ).order_by(sessions.c.start_at.desc())
    with engine.connect() as connection:
        rows = connection.execute(statement).mappings()
        clients: dict[int, dict] = {}
        for row in rows:
            clients.setdefault(row.user_id, dict(row))
        return list(clients.values())


def visits(
    engine: Engine,
    date_from: date | None,
    date_to: date | None,
    query: str | None,
    limit: int,
    offset: int,
    booking_id: int | None = None,
) -> tuple[list[RowMapping], int]:
    users = table(engine, "USERS")
    bookings = table(engine, "BOOKING")
    sessions = table(engine, "CLASS_SESSION")
    workflow = table(engine, "BOOKING_WORKFLOW")
    cards = table(engine, "CLIENT_MEMBERSHIP")
    plans = table(engine, "MEMBERSHIP")
    conditions = []
    if date_from is not None:
        conditions.append(sessions.c.start_at >= datetime.combine(date_from, time.min))
    if date_to is not None:
        end = datetime.combine(date_to, time.max) if date_to == date.max else datetime.combine(
            date_to + timedelta(days=1), time.min
        )
        comparison = sessions.c.start_at <= end if date_to == date.max else sessions.c.start_at < end
        conditions.append(comparison)
    if query:
        pattern = "%" + query.strip().casefold() + "%"
        conditions.append(or_(
            func.lower(users.c.full_name).like(pattern),
            func.lower(sessions.c.title).like(pattern),
        ))
    if booking_id is not None:
        conditions.append(bookings.c.booking_id == booking_id)
    effective_session_id = func.coalesce(
        workflow.c.proposed_session_id, bookings.c.session_id,
    )
    statement = select(
        bookings.c.booking_id, users.c.user_id, users.c.full_name.label("client_name"),
        users.c.phone.label("client_phone"), effective_session_id.label("session_id"), sessions.c.title,
        sessions.c.start_at.label("starts_at"),
        func.coalesce(workflow.c.status, bookings.c.status).label("status"),
        workflow.c.status.label("workflow_status"), bookings.c.attendance,
        plans.c.name.label("membership_name"),
    ).select_from(
        bookings.join(users, users.c.user_id == bookings.c.user_id)
        .outerjoin(workflow, workflow.c.booking_id == bookings.c.booking_id)
        .join(sessions, sessions.c.session_id == effective_session_id)
        .join(cards, cards.c.client_membership_id == bookings.c.client_membership_id)
        .join(plans, plans.c.membership_id == cards.c.membership_id)
    ).where(*conditions)
    with engine.connect() as connection:
        items = list(connection.execute(
            statement.order_by(sessions.c.start_at.desc(), bookings.c.booking_id.desc())
            .limit(limit).offset(offset)
        ).mappings())
        total = connection.scalar(
            select(func.count()).select_from(statement.order_by(None).subquery())
        )
    return items, total or 0


def payments(
    engine: Engine, date_from: date | None, date_to: date | None,
    method: str | None, limit: int, offset: int,
) -> tuple[list[RowMapping], int, Decimal]:
    payment = table(engine, "PAYMENT")
    users = table(engine, "USERS")
    cards = table(engine, "CLIENT_MEMBERSHIP")
    plans = table(engine, "MEMBERSHIP")
    conditions = []
    if date_from is not None:
        conditions.append(payment.c.payment_date >= datetime.combine(date_from, time.min))
    if date_to is not None:
        end = datetime.combine(date_to, time.max) if date_to == date.max else datetime.combine(
            date_to + timedelta(days=1), time.min
        )
        comparison = payment.c.payment_date <= end if date_to == date.max else payment.c.payment_date < end
        conditions.append(comparison)
    if method:
        conditions.append(payment.c.method == method)
    statement = select(
        payment.c.payment_id, payment.c.user_id, payment.c.client_membership_id,
        users.c.full_name.label("client_name"), plans.c.name.label("membership_name"),
        payment.c.amount, payment.c.payment_date, payment.c.method,
        payment.c.status, payment.c.reference,
    ).select_from(
        payment.join(users, users.c.user_id == payment.c.user_id)
        .join(cards, cards.c.client_membership_id == payment.c.client_membership_id)
        .join(plans, plans.c.membership_id == cards.c.membership_id)
    ).where(*conditions)
    with engine.connect() as connection:
        items = list(connection.execute(
            statement.order_by(payment.c.payment_date.desc(), payment.c.payment_id.desc())
            .limit(limit).offset(offset)
        ).mappings())
        total = connection.scalar(select(func.count()).select_from(payment).where(*conditions))
        total_paid = connection.scalar(
            select(func.coalesce(func.sum(payment.c.amount), 0)).where(
                *conditions, payment.c.status == "paid"
            )
        )
    return items, total or 0, total_paid or Decimal("0.00")


def payment_by_id(engine: Engine, payment_id: int) -> RowMapping | None:
    payment = table(engine, "PAYMENT")
    users = table(engine, "USERS")
    cards = table(engine, "CLIENT_MEMBERSHIP")
    plans = table(engine, "MEMBERSHIP")
    statement = select(
        payment.c.payment_id, payment.c.user_id, payment.c.client_membership_id,
        users.c.full_name.label("client_name"), plans.c.name.label("membership_name"),
        payment.c.amount, payment.c.payment_date, payment.c.method,
        payment.c.status, payment.c.reference,
    ).select_from(
        payment.join(users, users.c.user_id == payment.c.user_id)
        .join(cards, cards.c.client_membership_id == payment.c.client_membership_id)
        .join(plans, plans.c.membership_id == cards.c.membership_id)
    ).where(payment.c.payment_id == payment_id)
    with engine.connect() as connection:
        return connection.execute(statement).mappings().one_or_none()


def dashboard(engine: Engine) -> dict:
    users = table(engine, "USERS")
    cards = table(engine, "CLIENT_MEMBERSHIP")
    trainer_table = table(engine, "TRAINER")
    payments_table = table(engine, "PAYMENT")
    bookings = table(engine, "BOOKING")
    sessions = table(engine, "CLASS_SESSION")
    today = club_now().date()
    now = club_now()
    new_since = today - timedelta(days=29)
    month_starts: list[date] = []
    for offset in range(5, -1, -1):
        month_index = today.year * 12 + today.month - 1 - offset
        year, month_zero = divmod(month_index, 12)
        month_starts.append(date(year, month_zero + 1, 1))
    month_end = date(today.year, today.month, monthrange(today.year, today.month)[1]) + timedelta(days=1)
    attendance_start = today - timedelta(days=13)

    with engine.connect() as connection:
        client_count = connection.scalar(select(func.count()).select_from(users).where(
            func.lower(users.c.role) == "client"
        )) or 0
        active_clients = connection.scalar(select(
            func.count(func.distinct(cards.c.user_id))
        ).where(
            cards.c.status == "active",
            cards.c.start_date <= today,
            cards.c.end_date >= today,
            cards.c.remaining_visits > 0,
        )) or 0
        active_count = connection.scalar(select(func.count()).select_from(cards).where(
            cards.c.status == "active",
            cards.c.start_date <= today,
            cards.c.end_date >= today,
            cards.c.remaining_visits > 0,
        )) or 0
        trainer_count = connection.scalar(select(func.count()).select_from(trainer_table)) or 0
        new_count = connection.scalar(select(func.count()).select_from(users).where(
            func.lower(users.c.role) == "client", users.c.created_at >= new_since
        )) or 0
        revenue = connection.scalar(select(func.coalesce(func.sum(payments_table.c.amount), 0)).where(
            payments_table.c.status == "paid"
        )) or Decimal("0.00")
        revenue_rows = connection.execute(select(
            payments_table.c.payment_date, payments_table.c.amount,
        ).where(
            payments_table.c.status == "paid",
            payments_table.c.payment_date >= datetime.combine(month_starts[0], time.min),
            payments_table.c.payment_date < datetime.combine(month_end, time.min),
        )).all()
        visit_rows = connection.execute(select(
            sessions.c.start_at,
        ).select_from(sessions.join(bookings, bookings.c.session_id == sessions.c.session_id)).where(
            bookings.c.attendance == "attended",
            sessions.c.start_at >= datetime.combine(attendance_start, time.min),
            sessions.c.start_at < datetime.combine(today + timedelta(days=1), time.min),
        )).all()
        recent_clients = list(connection.execute(select(
            users.c.user_id, users.c.login, users.c.full_name, users.c.email,
            users.c.phone, users.c.role, users.c.created_at,
        ).where(func.lower(users.c.role) == "client").order_by(
            users.c.created_at.desc(), users.c.user_id.desc()
        ).limit(5)).mappings())
        recent_visits = list(connection.execute(select(
            bookings.c.booking_id, users.c.full_name.label("client_name"),
            sessions.c.title, sessions.c.start_at.label("starts_at"),
            bookings.c.attendance,
        ).select_from(
            bookings.join(users, users.c.user_id == bookings.c.user_id)
            .join(sessions, sessions.c.session_id == bookings.c.session_id)
        ).where(
            bookings.c.attendance.in_(("attended", "no_show")),
            sessions.c.start_at <= now,
        ).order_by(sessions.c.start_at.desc()).limit(8)).mappings())

    revenue_by_month = {month: Decimal("0.00") for month in month_starts}
    revenue_this_month = Decimal("0.00")
    for payment_date, amount in revenue_rows:
        payment_month = date(payment_date.year, payment_date.month, 1)
        if payment_month in revenue_by_month:
            revenue_by_month[payment_month] += Decimal(amount)
        if payment_month == date(today.year, today.month, 1):
            revenue_this_month += Decimal(amount)
    attendance_by_day = {attendance_start + timedelta(days=day): 0 for day in range(14)}
    for (starts_at,) in visit_rows:
        day = starts_at.date()
        if day in attendance_by_day:
            attendance_by_day[day] += 1
    return {
        "clients": client_count,
        "active_clients": active_clients,
        "active_memberships": active_count,
        "trainers": trainer_count,
        "revenue": revenue,
        "revenue_month": revenue_this_month,
        "visits_today": attendance_by_day[today],
        "new_clients": new_count,
        "attendance": [
            {"label": day.isoformat(), "value": count}
            for day, count in attendance_by_day.items()
        ],
        "revenue_trend": [
            {"label": month.strftime("%Y-%m"), "value": amount}
            for month, amount in revenue_by_month.items()
        ],
        "recent_clients": recent_clients,
        "recent_visits": recent_visits,
    }


def list_trainer_sessions(engine: Engine, user_id: int, day: date | None) -> list[RowMapping]:
    trainer_table = table(engine, "TRAINER")
    with engine.connect() as connection:
        trainer_id = connection.scalar(select(trainer_table.c.trainer_id).where(
            trainer_table.c.user_id == user_id
        ))
    if trainer_id is None:
        return []
    from app.repositories.schedule import SqlSchedule

    return [row for row in SqlSchedule(engine).list_sessions(day) if row.trainer_id == trainer_id]
