import secrets

import jwt
from pwdlib.exceptions import UnknownHashError

from app.core.config import settings
from app.core.security import create_access_token, decode_access_token, hash_password, verify_password
from app.repositories.users import UserRepository
from app.schemas.auth import Login, Role, Token

DUMMY_HASH = hash_password(secrets.token_urlsafe(32))
MEMBERS = (Role.CLIENT, Role.TRAINER, Role.MANAGER, Role.ADMIN)


def authenticate(login: Login, repository: UserRepository) -> Token | None:
    record = repository.credentials(login.email)
    hashed = record[1] if record and record[1] else DUMMY_HASH
    try:
        valid = verify_password(login.password.get_secret_value(), hashed)
    except (UnknownHashError, ValueError):
        return None
    if not valid or not record or not record[1] or record[2] not in MEMBERS:
        return None
    return Token(
        access_token=create_access_token(str(record[0])),
        expires_in=settings.access_token_expire_minutes * 60,
    )


def token_user_id(token: str) -> int | None:
    try:
        subject = decode_access_token(token)["sub"]
    except (jwt.InvalidTokenError, ValueError, TypeError, OverflowError):
        return None
    if not subject.isascii() or not subject.isdecimal() or len(subject) > 10:
        return None
    value = int(subject)
    return value if 0 < value <= 2147483647 else None
