from typing import Annotated

import jwt
from fastapi.security import HTTPAuthorizationCredentials
from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.exc import SQLAlchemyError

from app.api.auth import bearer, get_users, require_roles, unavailable
from app.core.security import revoke_access_token
from app.schemas.auth import Login, Profile, Token
from app.services.auth import MEMBERS, authenticate

router = APIRouter(
    tags=["Авторизация и профиль"],
    responses={503: {"description": "Хранилище пользователей недоступно"}},
)


@router.post("/auth/login", summary="Войти по электронной почте и паролю",
             responses={401: {"description": "Неверные учётные данные"}})
def login(data: Login, response: Response) -> Token:
    try:
        token = authenticate(data, get_users())
    except SQLAlchemyError:
        raise unavailable() from None
    if token is None:
        raise HTTPException(401, "Неверная почта или пароль")
    response.headers["Cache-Control"] = "no-store"
    return token


@router.get("/me", summary="Получить свой профиль",
            responses={401: {"description": "Требуется действующий токен"}})
def me(user: Annotated[Profile, Depends(require_roles(*MEMBERS))], response: Response) -> Profile:
    response.headers["Cache-Control"] = "no-store"
    return user


@router.post("/auth/logout", status_code=204, summary="Завершить текущую сессию",
             responses={401: {"description": "Требуется действующий токен"}})
def logout(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]) -> None:
    if credentials is not None:
        try:
            revoke_access_token(credentials.credentials)
            return
        except (jwt.InvalidTokenError, ValueError, TypeError, OverflowError):
            pass
    raise HTTPException(401, "Требуется действующий токен", headers={"WWW-Authenticate": "Bearer"})
