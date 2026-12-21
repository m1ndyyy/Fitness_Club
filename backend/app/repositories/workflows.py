from functools import lru_cache

from sqlalchemy import MetaData, Table, func, select
from sqlalchemy.engine import Engine, RowMapping


@lru_cache(maxsize=32)
def tables(engine: Engine) -> tuple[Table, Table, Table, Table]:
    metadata = MetaData()
    return (
        Table("BOOKING_WORKFLOW", metadata, autoload_with=engine, resolve_fks=False),
        Table("BOOKING_HISTORY", metadata, autoload_with=engine, resolve_fks=False),
        Table("MEMBERSHIP_REQUEST", metadata, autoload_with=engine, resolve_fks=False),
        Table("NOTIFICATION", metadata, autoload_with=engine, resolve_fks=False),
    )


def booking_requests(engine: Engine, status: str | None = None) -> list[RowMapping]:
    workflow, _, _, _ = tables(engine)
    booking = Table("BOOKING", MetaData(), autoload_with=engine, resolve_fks=False)
    session = Table("CLASS_SESSION", MetaData(), autoload_with=engine, resolve_fks=False)
    hall = Table("HALL", MetaData(), autoload_with=engine, resolve_fks=False)
    users = Table("USERS", MetaData(), autoload_with=engine, resolve_fks=False)
    card = Table("CLIENT_MEMBERSHIP", MetaData(), autoload_with=engine, resolve_fks=False)
    plan = Table("MEMBERSHIP", MetaData(), autoload_with=engine, resolve_fks=False)
    effective_session_id = func.coalesce(
        workflow.c.proposed_session_id, booking.c.session_id,
    )
    with engine.connect() as connection:
        query = select(
            booking.c.booking_id, booking.c.user_id, users.c.full_name.label("client_name"),
            users.c.phone.label("client_phone"), effective_session_id.label("session_id"), session.c.title,
            session.c.start_at.label("starts_at"), hall.c.name.label("hall"),
            plan.c.name.label("membership_name"), booking.c.booking_date,
            booking.c.attendance, booking.c.client_membership_id,
            workflow.c.status.label("workflow_status"),
            workflow.c.reason,
            workflow.c.original_session_id,
        ).select_from(
            workflow.join(booking, booking.c.booking_id == workflow.c.booking_id)
            .join(session, session.c.session_id == effective_session_id)
            .join(hall, hall.c.hall_id == session.c.hall_id)
            .join(users, users.c.user_id == booking.c.user_id)
            .join(card, card.c.client_membership_id == booking.c.client_membership_id)
            .join(plan, plan.c.membership_id == card.c.membership_id)
        )
        if status:
            query = query.where(workflow.c.status == status)
        return list(connection.execute(
            query.order_by(workflow.c.updated_at.desc(), workflow.c.booking_id.desc())
        ).mappings())


def client_booking_requests(engine: Engine, user_id: int) -> list[RowMapping]:
    workflow, _, _, _ = tables(engine)
    booking = Table("BOOKING", MetaData(), autoload_with=engine, resolve_fks=False)
    session = Table("CLASS_SESSION", MetaData(), autoload_with=engine, resolve_fks=False)
    hall = Table("HALL", MetaData(), autoload_with=engine, resolve_fks=False)
    users = Table("USERS", MetaData(), autoload_with=engine, resolve_fks=False)
    card = Table("CLIENT_MEMBERSHIP", MetaData(), autoload_with=engine, resolve_fks=False)
    plan = Table("MEMBERSHIP", MetaData(), autoload_with=engine, resolve_fks=False)
    effective_session_id = func.coalesce(
        workflow.c.proposed_session_id, booking.c.session_id,
    )
    query = select(
        booking.c.booking_id, booking.c.user_id, users.c.full_name.label("client_name"),
        users.c.phone.label("client_phone"), effective_session_id.label("session_id"),
        booking.c.client_membership_id, booking.c.booking_date, booking.c.attendance,
        session.c.title, session.c.start_at.label("starts_at"),
        hall.c.name.label("hall"), plan.c.name.label("membership_name"),
        workflow.c.status.label("workflow_status"), workflow.c.reason,
        workflow.c.original_session_id,
    ).select_from(
        workflow.join(booking, booking.c.booking_id == workflow.c.booking_id)
        .join(session, session.c.session_id == effective_session_id)
        .join(hall, hall.c.hall_id == session.c.hall_id)
        .join(users, users.c.user_id == booking.c.user_id)
        .join(card, card.c.client_membership_id == booking.c.client_membership_id)
        .join(plan, plan.c.membership_id == card.c.membership_id)
    ).where(booking.c.user_id == user_id).order_by(
        session.c.start_at.desc(), booking.c.booking_id.desc(),
    )
    with engine.connect() as connection:
        return list(connection.execute(query).mappings())


def booking_history(engine: Engine, booking_id: int) -> list[RowMapping]:
    _, history, _, _ = tables(engine)
    with engine.connect() as connection:
        query = select(history).where(history.c.booking_id == booking_id).order_by(
            history.c.created_at, history.c.event_id,
        )
        return list(connection.execute(query).mappings())


def membership_requests(engine: Engine, status: str | None = None) -> list[RowMapping]:
    _, _, requests, _ = tables(engine)
    users = Table("USERS", MetaData(), autoload_with=engine, resolve_fks=False)
    plans = Table("MEMBERSHIP", MetaData(), autoload_with=engine, resolve_fks=False)
    query = select(
        requests.c.request_id, requests.c.user_id, users.c.full_name.label("client_name"),
        users.c.phone.label("client_phone"), requests.c.membership_id,
        plans.c.name.label("membership_name"), plans.c.price, plans.c.visit_count,
        plans.c.duration_days, requests.c.status, requests.c.reason,
        requests.c.client_membership_id, requests.c.created_at,
    ).select_from(
        requests.join(users, users.c.user_id == requests.c.user_id)
        .join(plans, plans.c.membership_id == requests.c.membership_id)
    )
    if status:
        query = query.where(requests.c.status == status)
    with engine.connect() as connection:
        return list(connection.execute(
            query.order_by(requests.c.created_at.desc(), requests.c.request_id.desc())
        ).mappings())


def client_membership_requests(engine: Engine, user_id: int) -> list[RowMapping]:
    _, _, requests, _ = tables(engine)
    plans = Table("MEMBERSHIP", MetaData(), autoload_with=engine, resolve_fks=False)
    query = select(
        requests.c.request_id, requests.c.user_id, requests.c.membership_id,
        plans.c.name.label("membership_name"), plans.c.price, plans.c.visit_count,
        plans.c.duration_days, requests.c.status, requests.c.reason,
        requests.c.client_membership_id, requests.c.created_at,
    ).select_from(
        requests.join(plans, plans.c.membership_id == requests.c.membership_id)
    ).where(requests.c.user_id == user_id).order_by(
        requests.c.created_at.desc(), requests.c.request_id.desc(),
    )
    with engine.connect() as connection:
        return list(connection.execute(query).mappings())


def notifications(engine: Engine, user_id: int) -> list[RowMapping]:
    _, _, _, notification = tables(engine)
    with engine.connect() as connection:
        query = select(notification).where(
            notification.c.user_id == user_id,
        ).order_by(notification.c.created_at.desc(), notification.c.notification_id.desc()).limit(100)
        return list(connection.execute(query).mappings())


def unread_count(engine: Engine, user_id: int) -> int:
    _, _, _, notification = tables(engine)
    with engine.connect() as connection:
        return connection.scalar(select(func.count()).select_from(notification).where(
            notification.c.user_id == user_id,
            notification.c.read_at.is_(None),
        )) or 0
