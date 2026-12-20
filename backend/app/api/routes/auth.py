from typing import Annotated
from uuid import uuid4

import jwt
from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.security import HTTPAuthorizationCredentials
from pwdlib.exceptions import UnknownHashError
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.api.auth import bearer, get_users, require_roles, unavailable
from app.core.config import settings
from app.core.security import create_access_token, hash_password, revoke_access_token, verify_password
from app.schemas.auth import ClientRegistration, Login, Profile, Token
from app.schemas.staff import ProfileUpdate, UserCreate
from app.services.auth import MEMBERS, authenticate
from app.services import staff as staff_service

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


@router.post(
    "/auth/register",
    response_model=Token,
    status_code=201,
    summary="Создать аккаунт клиента",
    responses={
        409: {"description": "Аккаунт с таким адресом уже существует"},
        503: {"description": "Хранилище пользователей недоступно"},
    },
)
def register(data: ClientRegistration, response: Response) -> Token:
    try:
        users = get_users()
        if users.email_exists(data.email):
            raise HTTPException(409, "Аккаунт с таким адресом уже существует. Войдите в систему.")
        created = staff_service.create_user(
            users.engine,
            UserCreate(
                login=f"client_{uuid4().hex}",
                full_name=data.full_name,
                email=data.email,
                password=data.password,
                phone=data.phone,
                role="client",
            ),
        )
    except IntegrityError:
        raise HTTPException(409, "Аккаунт с таким адресом уже существует. Войдите в систему.") from None
    except SQLAlchemyError:
        raise unavailable() from None
    response.headers["Cache-Control"] = "no-store"
    return Token(
        access_token=create_access_token(str(created["user_id"])),
        expires_in=settings.access_token_expire_minutes * 60,
    )


@router.get("/me", summary="Получить свой профиль",
            responses={401: {"description": "Требуется действующий токен"}})
def me(user: Annotated[Profile, Depends(require_roles(*MEMBERS))], response: Response) -> Profile:
    response.headers["Cache-Control"] = "no-store"
    return user


@router.patch("/me", summary="Обновить профиль и пароль")
def update_me(
    data: ProfileUpdate,
    user: Annotated[Profile, Depends(require_roles(*MEMBERS))],
    response: Response,
) -> Profile:
    users = get_users()
    password_hash = None
    try:
        if data.new_password is not None:
            if data.current_password is None:
                raise HTTPException(422, "Для смены пароля укажите текущий пароль")
            record = users.credentials(user.email)
            if record is None or not record[1]:
                raise HTTPException(409, "Для этой учётной записи нельзя проверить текущий пароль")
            try:
                valid = verify_password(data.current_password.get_secret_value(), record[1])
            except (UnknownHashError, ValueError):
                valid = False
            if not valid:
                raise HTTPException(400, "Текущий пароль указан неверно")
            password_hash = hash_password(data.new_password.get_secret_value())
        updated = staff_service.profile_update(users.engine, user.user_id, data, password_hash)
    except SQLAlchemyError:
        raise unavailable() from None
    updated["role"] = str(updated["role"]).casefold()
    response.headers["Cache-Control"] = "no-store"
    return Profile.model_validate(updated)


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
