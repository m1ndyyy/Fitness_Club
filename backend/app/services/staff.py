from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError

from app.core.clock import club_now
from app.core.security import hash_password
from app.repositories.admin import table
from app.repositories import staff as repository
from app.repositories.workflows import tables as workflow_tables
from app.schemas.staff import MembershipAssignment, PaymentCreate, UserCreate, UserPatch


def create_user(engine: Engine, data: UserCreate) -> dict:
    users = table(engine, "USERS")
    with engine.begin() as connection:
        result = connection.execute(users.insert().values(
            login=data.login,
            full_name=data.full_name,
            email=data.email,
            password_hash=hash_password(data.password.get_secret_value()),
            phone=data.phone,
            role=data.role,
            created_at=club_now().date(),
        ))
        user_id = result.inserted_primary_key[0]
        if data.role == "trainer":
            trainers = table(engine, "TRAINER")
            connection.execute(trainers.insert().values(
                user_id=user_id,
                specialization=data.specialization,
                experience_years=data.experience_years,
            ))
        row = connection.execute(select(users).where(users.c.user_id == user_id)).mappings().one()
    return dict(row)


def update_user(engine: Engine, user_id: int, data: UserPatch) -> dict:
    users = table(engine, "USERS")
    changes = data.model_dump(exclude_unset=True)
    password = changes.pop("password", None)
    if password is not None:
        changes["password_hash"] = hash_password(password.get_secret_value())
    with engine.begin() as connection:
        result = connection.execute(
            users.update().where(users.c.user_id == user_id).values(**changes)
        )
        if result.rowcount != 1:
            raise HTTPException(404, "Пользователь не найден")
        return dict(connection.execute(
            select(users).where(users.c.user_id == user_id)
        ).mappings().one())


def delete_user(engine: Engine, user_id: int) -> None:
    users = table(engine, "USERS")
    try:
        with engine.begin() as connection:
            user = connection.execute(select(users).where(
                users.c.user_id == user_id
            )).mappings().one_or_none()
            if user is None:
                raise HTTPException(404, "Пользователь не найден")
            trainers = table(engine, "TRAINER")
            sessions = table(engine, "CLASS_SESSION")
            trainer = connection.execute(select(trainers).where(
                trainers.c.user_id == user_id
            )).mappings().one_or_none()
            if trainer is not None:
                linked = connection.scalar(select(sessions.c.session_id).where(
                    sessions.c.trainer_id == trainer.trainer_id
                ).limit(1))
                if linked is not None:
                    raise HTTPException(409, "Нельзя удалить тренера с расписанием занятий")
                connection.execute(trainers.delete().where(trainers.c.user_id == user_id))
            connection.execute(users.delete().where(users.c.user_id == user_id))
    except IntegrityError:
        raise HTTPException(409, "Пользователь связан с историей клуба") from None


def assign_membership(
    engine: Engine, user_id: int, data: MembershipAssignment,
) -> tuple[dict, int | None]:
    users = table(engine, "USERS")
    plans = table(engine, "MEMBERSHIP")
    cards = table(engine, "CLIENT_MEMBERSHIP")
    payments = table(engine, "PAYMENT")
    _, _, _, notifications = workflow_tables(engine)
    with engine.begin() as connection:
        user = connection.execute(select(users).where(
            users.c.user_id == user_id, func.lower(users.c.role) == "client"
        )).mappings().one_or_none()
        if user is None:
            raise HTTPException(404, "Клиент не найден")
        plan = connection.execute(select(plans).where(
            plans.c.membership_id == data.membership_id
        )).mappings().one_or_none()
        if plan is None:
            raise HTTPException(404, "Тариф не найден")
        if plan.visit_count <= 0 or plan.duration_days <= 0:
            raise HTTPException(409, "Тариф недоступен")
        today = club_now().date()
        card_result = connection.execute(cards.insert().values(
            user_id=user_id,
            membership_id=data.membership_id,
            start_date=today,
            end_date=today + timedelta(days=plan.duration_days - 1),
            remaining_visits=plan.visit_count,
            status="active",
        ))
        card_id = card_result.inserted_primary_key[0]
        payment_id = None
        if plan.price > 0:
            payment_result = connection.execute(payments.insert().values(
                user_id=user_id,
                client_membership_id=card_id,
                amount=plan.price,
                payment_date=club_now(),
                method=data.method,
                status="paid",
            ))
            payment_id = payment_result.inserted_primary_key[0]
        connection.execute(notifications.insert().values(
            user_id=user_id, category="membership", title="Абонемент оформлен",
            message=f"Тариф «{plan.name}» оформлен сотрудником клуба.",
            booking_id=None, membership_request_id=None,
            created_at=club_now(), read_at=None,
        ))
        row = connection.execute(
            select(cards.c.client_membership_id, cards.c.membership_id, plans.c.name,
                   plans.c.price, cards.c.start_date, cards.c.end_date,
                   cards.c.remaining_visits, cards.c.status)
            .select_from(cards.join(plans, plans.c.membership_id == cards.c.membership_id))
            .where(cards.c.client_membership_id == card_id)
        ).mappings().one()
    return dict(row), payment_id


def create_payment(engine: Engine, data: PaymentCreate) -> dict:
    users = table(engine, "USERS")
    cards = table(engine, "CLIENT_MEMBERSHIP")
    payments = table(engine, "PAYMENT")
    _, _, _, notifications = workflow_tables(engine)
    with engine.begin() as connection:
        card = connection.execute(select(
            cards.c.client_membership_id, cards.c.user_id
        ).where(cards.c.client_membership_id == data.client_membership_id)).mappings().one_or_none()
        if card is None or card.user_id != data.user_id:
            raise HTTPException(404, "Абонемент клиента не найден")
        user = connection.execute(select(users.c.user_id).where(
            users.c.user_id == data.user_id, func.lower(users.c.role) == "client"
        )).one_or_none()
        if user is None:
            raise HTTPException(404, "Клиент не найден")
        result = connection.execute(payments.insert().values(
            user_id=data.user_id,
            client_membership_id=data.client_membership_id,
            amount=data.amount,
            payment_date=club_now(),
            method=data.method,
            status="paid",
            reference=data.reference,
        ))
        payment_id = result.inserted_primary_key[0]
        connection.execute(notifications.insert().values(
            user_id=data.user_id, category="payment", title="Оплата подтверждена",
            message=f"Оплата абонемента №{data.client_membership_id} подтверждена.",
            booking_id=None, membership_request_id=None,
            created_at=club_now(), read_at=None,
        ))
    return {"payment_id": payment_id}


def profile_update(engine: Engine, user_id: int, data, password_hash: str | None = None) -> dict:
    users = table(engine, "USERS")
    changes = data.model_dump(exclude_unset=True, exclude={"current_password", "new_password"})
    if password_hash is not None:
        changes["password_hash"] = password_hash
    if not changes:
        raise HTTPException(422, "Нет данных для изменения")
    try:
        with engine.begin() as connection:
            result = connection.execute(
                users.update().where(users.c.user_id == user_id).values(**changes)
            )
            if result.rowcount != 1:
                raise HTTPException(404, "Пользователь не найден")
            row = connection.execute(select(
                users.c.user_id, users.c.full_name.label("name"), users.c.email,
                users.c.phone, users.c.role, users.c.created_at,
            ).where(users.c.user_id == user_id)).mappings().one()
    except IntegrityError:
        raise HTTPException(409, "Электронная почта уже используется") from None
    return dict(row)
