from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.exc import SQLAlchemyError

from app.repositories.users import UserRepository, get_engine
from app.schemas.auth import Profile, Role
from app.services.auth import MEMBERS, token_user_id

bearer = HTTPBearer(auto_error=False, bearerFormat="JWT")


def unavailable() -> HTTPException:
    return HTTPException(503, "Хранилище пользователей недоступно")


def get_users() -> UserRepository:
    try:
        engine = get_engine()
    except (SQLAlchemyError, ImportError):
        raise unavailable() from None
    if engine is None:
        raise unavailable()
    return UserRepository(engine)


def current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> Profile:
    unauthorized = HTTPException(
        401, "Требуется действующий токен", headers={"WWW-Authenticate": "Bearer"}
    )
    user_id = token_user_id(credentials.credentials) if credentials else None
    if user_id is None:
        raise unauthorized
    try:
        profile = get_users().profile(user_id)
    except SQLAlchemyError:
        raise unavailable() from None
    if profile is None or profile.role not in MEMBERS:
        raise unauthorized
    return profile


def require_roles(*roles: Role) -> Callable[..., Profile]:
    def check(user: Annotated[Profile, Depends(current_user)]) -> Profile:
        if user.role not in roles:
            raise HTTPException(403, "Недостаточно прав")
        return user

    return check
