from threading import Lock
from time import time
from uuid import uuid4
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher

from app.core.config import settings

password_hasher = PasswordHash((Argon2Hasher(),))
ALGORITHM = "HS256"
_process_id = uuid4().hex
_revoked: dict[str, int] = {}
_lock = Lock()


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    return password_hasher.verify(password, hashed_password)


def create_access_token(subject: str) -> str:
    if not subject.strip():
        raise ValueError("Идентификатор пользователя не может быть пустым")
    now = datetime.now(UTC)
    expires = now + timedelta(minutes=settings.access_token_expire_minutes)
    return jwt.encode(
        {"sub": subject, "iat": now, "exp": expires, "jti": uuid4().hex, "iss": _process_id},
        settings.secret_key.get_secret_value(),
        algorithm=ALGORITHM,
    )


def decode_access_token(token: str) -> dict[str, Any]:
    payload = jwt.decode(
        token,
        settings.secret_key.get_secret_value(),
        algorithms=[ALGORITHM],
        issuer=_process_id,
        options={"require": ["sub", "iat", "exp", "jti", "iss"]},
    )
    if not payload["sub"].strip():
        raise jwt.InvalidTokenError("Пустой идентификатор пользователя")
    with _lock:
        if payload["jti"] in _revoked:
            raise jwt.InvalidTokenError("Session closed")
    return payload


def revoke_access_token(token: str) -> None:
    payload = decode_access_token(token)
    with _lock:
        now = time()
        for key in [key for key, expiry in _revoked.items() if expiry <= now]:
            del _revoked[key]
        _revoked[payload["jti"]] = payload["exp"]
