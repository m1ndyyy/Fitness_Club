from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, PositiveInt, SecretStr


class Role(StrEnum):
    GUEST = "guest"
    CLIENT = "client"
    MANAGER = "manager"
    ADMIN = "admin"


class Login(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(max_length=150, pattern=r"^[^@\s]+@[^@\s]+$", description="Электронная почта")
    password: SecretStr = Field(min_length=1, max_length=1024, description="Пароль")


class Token(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int = Field(description="Срок действия в секундах")


class Profile(BaseModel):
    user_id: PositiveInt
    name: str
    email: str
    phone: str | None
    role: Role
    created_at: datetime
