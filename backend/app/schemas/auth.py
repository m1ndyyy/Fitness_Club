from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, PositiveInt, SecretStr, field_validator


class Role(StrEnum):
    GUEST = "guest"
    CLIENT = "client"
    TRAINER = "trainer"
    MANAGER = "manager"
    ADMIN = "admin"


class Login(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    email: str = Field(max_length=150, pattern=r"^[^@\s]+@[^@\s]+$", description="Электронная почта")
    password: SecretStr = Field(min_length=1, max_length=1024, description="Пароль")

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.casefold()


class ClientRegistration(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    full_name: str = Field(min_length=2, max_length=100)
    email: str = Field(min_length=5, max_length=150, pattern=r"^[^@\s]+@[^@\s]+$")
    phone: str = Field(min_length=3, max_length=30)
    password: SecretStr = Field(min_length=10, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.casefold()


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
