from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.exc import IntegrityError

from app.api.auth import require_roles
from app.api.routes.bookings import Database
from app.repositories import staff as repository
from app.schemas.auth import Profile, Role
from app.schemas.bookings import Id
from app.schemas.schedule import SessionSummary
from app.schemas.staff import (
    AssignedMembership,
    ClientDetail,
    ClientPage,
    ClientSummary,
    DashboardData,
    MembershipAssignment,
    PaymentCreate,
    PaymentItem,
    PaymentPage,
    TrainerClient,
    TrainerSummary,
    UserCreate,
    UserPatch,
    UserSummary,
    VisitPage,
    VisitSummary,
)
from app.services import staff as service
from app.services import attendance as attendance_service

staff_router = APIRouter(
    prefix="/staff",
    tags=["Работа клуба"],
    dependencies=[Depends(require_roles(Role.ADMIN, Role.MANAGER))],
)
trainer_router = APIRouter(
    prefix="/trainer",
    tags=["Кабинет тренера"],
    dependencies=[Depends(require_roles(Role.TRAINER))],
)
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]


def _role_value(row: dict) -> dict:
    value = dict(row)
    if "role" in value:
        value["role"] = str(value["role"]).casefold()
    return value


@staff_router.get("/dashboard", response_model=DashboardData, summary="Сводная панель клуба")
def get_dashboard(engine: Database) -> DashboardData:
    data = repository.dashboard(engine)
    data["recent_clients"] = [_role_value(row) for row in data["recent_clients"]]
    return DashboardData.model_validate(data)


@staff_router.get("/clients", response_model=ClientPage, summary="Список клиентов")
def list_clients(
    engine: Database,
    q: str | None = Query(default=None, max_length=100),
    limit: Limit = 20,
    offset: Offset = 0,
) -> ClientPage:
    rows, total = repository.list_clients(engine, q, limit, offset)
    return ClientPage(items=[ClientSummary.model_validate(_role_value(row)) for row in rows], total=total)


@staff_router.post("/clients", response_model=ClientSummary, status_code=201, summary="Добавить клиента")
def create_client(data: UserCreate, engine: Database) -> ClientSummary:
    if data.role != "client":
        raise HTTPException(422, "Для этого действия можно создать только клиента")
    try:
        created = service.create_user(engine, data)
    except IntegrityError:
        raise HTTPException(409, "Логин или электронная почта уже используются") from None
    result = repository.get_client(engine, created["user_id"])
    return ClientSummary.model_validate(_role_value(result))


@staff_router.get("/clients/{user_id}", response_model=ClientDetail, summary="Карточка клиента")
def get_client(user_id: Id, engine: Database) -> ClientDetail:
    profile, memberships, visits = repository.client_detail(engine, user_id)
    if profile is None:
        raise HTTPException(404, "Клиент не найден")
    return ClientDetail(
        profile=ClientSummary.model_validate(_role_value(profile)),
        memberships=memberships,
        visits=visits,
    )


@staff_router.patch("/clients/{user_id}", response_model=ClientSummary, summary="Изменить клиента")
def update_client(user_id: Id, data: UserPatch, engine: Database) -> ClientSummary:
    if repository.get_client(engine, user_id) is None:
        raise HTTPException(404, "Клиент не найден")
    try:
        service.update_user(engine, user_id, data)
    except IntegrityError:
        raise HTTPException(409, "Электронная почта уже используется") from None
    result = repository.get_client(engine, user_id)
    return ClientSummary.model_validate(_role_value(result))


@staff_router.delete(
    "/clients/{user_id}", status_code=204, summary="Удалить клиента",
    dependencies=[Depends(require_roles(Role.ADMIN))],
)
def delete_client(user_id: Id, engine: Database) -> None:
    if repository.get_client(engine, user_id) is None:
        raise HTTPException(404, "Клиент не найден")
    service.delete_user(engine, user_id)


@staff_router.post(
    "/clients/{user_id}/memberships", response_model=AssignedMembership,
    status_code=201, summary="Назначить и оплатить абонемент",
)
def assign_membership(
    user_id: Id, data: MembershipAssignment, engine: Database,
) -> AssignedMembership:
    membership, payment_id = service.assign_membership(engine, user_id, data)
    return AssignedMembership(membership=membership, payment_id=payment_id)


@staff_router.get("/trainers", response_model=list[TrainerSummary], summary="Тренеры и закреплённые клиенты")
def list_trainers(engine: Database) -> list[TrainerSummary]:
    return [TrainerSummary.model_validate(row) for row in repository.trainers(engine)]


@staff_router.post("/payments", response_model=PaymentItem, status_code=201, summary="Зафиксировать оплату")
def add_payment(data: PaymentCreate, engine: Database) -> PaymentItem:
    created = service.create_payment(engine, data)
    payment = repository.payment_by_id(engine, created["payment_id"])
    if payment is None:
        raise HTTPException(500, "Не удалось прочитать платёж после сохранения")
    return PaymentItem.model_validate(payment)


@staff_router.get("/payments", response_model=PaymentPage, summary="Платежи и доходы")
def list_payments(
    engine: Database,
    date_from: date | None = None,
    date_to: date | None = None,
    method: Annotated[str | None, Query(pattern="^(cash|card|transfer)$")] = None,
    limit: Limit = 50,
    offset: Offset = 0,
) -> PaymentPage:
    if date_from is not None and date_to is not None and date_from > date_to:
        raise HTTPException(422, "Начальная дата позже конечной")
    rows, total, total_paid = repository.payments(engine, date_from, date_to, method, limit, offset)
    return PaymentPage(items=[PaymentItem.model_validate(row) for row in rows], total=total, total_paid=total_paid)


@staff_router.get("/visits", response_model=VisitPage, summary="История посещений и записей")
def list_visits(
    engine: Database,
    date_from: date | None = None,
    date_to: date | None = None,
    q: str | None = Query(default=None, max_length=100),
    limit: Limit = 50,
    offset: Offset = 0,
) -> VisitPage:
    if date_from is not None and date_to is not None and date_from > date_to:
        raise HTTPException(422, "Начальная дата позже конечной")
    rows, total = repository.visits(engine, date_from, date_to, q, limit, offset)
    return VisitPage(items=[VisitSummary.model_validate(row) for row in rows], total=total)


@staff_router.put(
    "/visits/{booking_id}/attendance", response_model=VisitSummary,
    summary="Отметить посещение или неявку",
)
def mark_visit(
    booking_id: Id,
    manager: Annotated[Profile, Depends(require_roles(Role.ADMIN, Role.MANAGER))],
    engine: Database,
    outcome: Literal["attended", "no_show"] = "attended",
) -> VisitSummary:
    attendance_service.mark(engine, booking_id, manager.user_id, outcome)
    rows, _ = repository.visits(engine, None, None, None, 1, 0, booking_id)
    visit = rows[0] if rows else None
    if visit is None:
        raise HTTPException(404, "Запись не найдена")
    return VisitSummary.model_validate(visit)


@trainer_router.get("/schedule", response_model=list[SessionSummary], summary="Расписание тренера")
def trainer_schedule(
    trainer: Annotated[Profile, Depends(require_roles(Role.TRAINER))],
    engine: Database,
    day: date | None = None,
) -> list[SessionSummary]:
    return [SessionSummary.model_validate(row) for row in repository.list_trainer_sessions(
        engine, trainer.user_id, day
    )]


@trainer_router.get("/clients", response_model=list[TrainerClient], summary="Клиенты тренера")
def trainer_clients(
    trainer: Annotated[Profile, Depends(require_roles(Role.TRAINER))],
    engine: Database,
) -> list[TrainerClient]:
    return [TrainerClient.model_validate(row) for row in repository.trainer_clients(
        engine, trainer.user_id
    )]


@staff_router.get("/profile", response_model=Profile, summary="Профиль сотрудника")
def staff_profile(profile: Annotated[Profile, Depends(require_roles(Role.ADMIN, Role.MANAGER))]) -> Profile:
    return profile


router = APIRouter()
router.include_router(staff_router)
router.include_router(trainer_router)
