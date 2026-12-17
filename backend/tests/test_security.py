import secrets
from time import time

import jwt
import pytest

from app.core.config import settings
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


def test_correct_password() -> None:
    hashed = hash_password("example")
    assert hashed.startswith("$argon2id$")
    assert verify_password("example", hashed)


def test_wrong_password() -> None:
    assert not verify_password("wrong", hash_password("example"))


def test_access_token() -> None:
    payload = decode_access_token(create_access_token("42"))
    assert payload["sub"] == "42"
    assert payload["exp"] - payload["iat"] == settings.access_token_expire_minutes * 60


def claims() -> dict[str, str | int]:
    now = int(time())
    payload = decode_access_token(create_access_token("42"))
    return {**payload, "iat": now - 60, "exp": now + 60}


def test_expired_token() -> None:
    payload = claims()
    payload["exp"] = int(time()) - 1
    token = jwt.encode(payload, settings.secret_key.get_secret_value(), algorithm="HS256")
    with pytest.raises(jwt.ExpiredSignatureError):
        decode_access_token(token)


def test_invalid_signature() -> None:
    token = jwt.encode(claims(), secrets.token_hex(32), algorithm="HS256")
    with pytest.raises(jwt.InvalidSignatureError):
        decode_access_token(token)


def test_damaged_token() -> None:
    with pytest.raises(jwt.DecodeError):
        decode_access_token("damaged")


@pytest.mark.parametrize("missing", ["sub", "iat", "exp", "jti", "iss"])
def test_missing_claim(missing: str) -> None:
    payload = claims()
    del payload[missing]
    token = jwt.encode(payload, settings.secret_key.get_secret_value(), algorithm="HS256")
    with pytest.raises(jwt.MissingRequiredClaimError) as error:
        decode_access_token(token)
    assert error.value.claim == missing
