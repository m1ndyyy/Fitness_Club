from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr, model_validator

from app.schemas.bookings import Id, effective_membership_status

UserRole = Literal["client", "trainer", "manager", "admin"]


class UserCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    login: str = Field(min_length=3, max_length=50, pattern=r"^[A-Za-z0-9._-]+$")
    full_name: str = Field(min_length=2, max_length=100)
    email: str = Field(min_length=5, max_length=150, pattern=r"^[^@\s]+@[^@\s]+$")
    password: SecretStr = Field(min_length=8, max_length=128)
    phone: str = Field(min_length=3, max_length=30)
    role: UserRole
    specialization: str | None = Field(default=None, min_length=1, max_length=150)
    experience_years: int | None = Field(default=None, ge=0, le=100)

    @model_validator(mode="after")
    def validate_trainer(self) -> "UserCreate":
        if self.role == "trainer" and not self.specialization:
            raise ValueError("Для тренера укажите специализацию")
        if self.role != "trainer" and self.specialization is not None:
            raise ValueError("Специализация доступна только для роли тренера")
        return self


class UserPatch(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    full_name: str | None = Field(default=None, min_length=2, max_length=100)
    email: str | None = Field(default=None, min_length=5, max_length=150, pattern=r"^[^@\s]+@[^@\s]+$")
    phone: str | None = Field(default=None, min_length=3, max_length=30)
    password: SecretStr | None = Field(default=None, min_length=8, max_length=128)

    @model_validator(mode="after")
    def require_changes(self) -> "UserPatch":
        if not self.model_fields_set:
            raise ValueError("Укажите изменяемые поля")
        return self


class UserSummary(BaseModel):
    user_id: Id
    login: str
    full_name: str
    email: str
    phone: str
    role: UserRole
    created_at: date | datetime
    specialization: str | None = None


class UserPage(BaseModel):
    items: list[UserSummary]
    total: int = Field(ge=0)


class TrainerSummary(BaseModel):
    trainer_id: Id
    user_id: Id
    full_name: str
    email: str
    phone: str
    specialization: str
    experience_years: int | None
    client_count: int = Field(ge=0)


class TrainerClient(BaseModel):
    user_id: Id
    full_name: str
    email: str
    phone: str
    last_session: datetime


class VisitSummary(BaseModel):
    booking_id: Id
    user_id: Id
    client_name: str
    client_phone: str | None
    session_id: Id
    title: str
    starts_at: datetime
    status: str
    workflow_status: str | None = None
    attendance: str
    membership_name: str


class VisitPage(BaseModel):
    items: list[VisitSummary]
    total: int = Field(ge=0)


class ClientSummary(UserSummary):
    active_memberships: int = Field(ge=0)


class ClientPage(BaseModel):
    items: list[ClientSummary]
    total: int = Field(ge=0)


class ClientMembershipItem(BaseModel):
    client_membership_id: Id
    membership_id: Id
    name: str
    price: Decimal
    start_date: date
    end_date: date
    remaining_visits: int = Field(ge=0)
    status: str

    @model_validator(mode="after")
    def current_status(self) -> "ClientMembershipItem":
        self.status = effective_membership_status(
            self.status, self.start_date, self.end_date, self.remaining_visits,
        )
        return self


class ClientVisitItem(BaseModel):
    booking_id: Id
    session_id: Id
    title: str
    starts_at: datetime
    booking_date: datetime
    status: str
    workflow_status: str | None = None
    attendance: str


class ClientDetail(BaseModel):
    profile: ClientSummary
    memberships: list[ClientMembershipItem]
    visits: list[ClientVisitItem]


class MembershipAssignment(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    membership_id: Id
    method: Literal["cash", "card", "transfer"]


class AssignedMembership(BaseModel):
    membership: ClientMembershipItem
    payment_id: Id | None


class PaymentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    user_id: Id
    client_membership_id: Id
    amount: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    method: Literal["cash", "card", "transfer"]
    reference: str | None = Field(default=None, max_length=200)


class PaymentItem(BaseModel):
    payment_id: Id
    user_id: Id
    client_membership_id: Id
    client_name: str
    membership_name: str
    amount: Decimal
    payment_date: datetime
    method: Literal["cash", "card", "transfer"]
    status: Literal["paid", "refunded"]
    reference: str | None


class PaymentPage(BaseModel):
    items: list[PaymentItem]
    total: int = Field(ge=0)
    total_paid: Decimal


class MetricPoint(BaseModel):
    label: str
    value: int | Decimal


class VisitPreview(BaseModel):
    booking_id: Id
    client_name: str
    title: str
    starts_at: datetime
    attendance: str


class DashboardData(BaseModel):
    clients: int = Field(ge=0)
    active_clients: int = Field(ge=0)
    active_memberships: int = Field(ge=0)
    trainers: int = Field(ge=0)
    revenue: Decimal
    revenue_month: Decimal
    visits_today: int = Field(ge=0)
    new_clients: int = Field(ge=0)
    attendance: list[MetricPoint]
    revenue_trend: list[MetricPoint]
    recent_clients: list[UserSummary]
    recent_visits: list[VisitPreview]


class ProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    full_name: str | None = Field(default=None, min_length=2, max_length=100)
    email: str | None = Field(default=None, min_length=5, max_length=150, pattern=r"^[^@\s]+@[^@\s]+$")
    phone: str | None = Field(default=None, min_length=3, max_length=30)
    current_password: SecretStr | None = None
    new_password: SecretStr | None = Field(default=None, min_length=8, max_length=128)

    @model_validator(mode="after")
    def validate_changes(self) -> "ProfileUpdate":
        changed = self.model_fields_set - {"current_password", "new_password"}
        password_change = self.new_password is not None
        if not changed and not password_change:
            raise ValueError("Укажите изменяемые данные")
        if password_change and self.current_password is None:
            raise ValueError("Для смены пароля укажите текущий пароль")
        return self
