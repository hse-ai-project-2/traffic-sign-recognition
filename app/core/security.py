# пароли и токены

from datetime import UTC, datetime, timedelta
from typing import Literal

import jwt
from pwdlib import PasswordHash
from pydantic import BaseModel, ValidationError

from app.core.config import Settings

Role = Literal["admin", "user"]

# recommended() это argon2id, соль добавляется сама
password_hash = PasswordHash.recommended()


class TokenPayload(BaseModel):
    sub: str
    role: Role


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    return password_hash.verify(password, hashed)


def create_access_token(
    subject: str,
    role: Role,
    settings: Settings,
    expires_delta: timedelta | None = None,
) -> str:
    now = datetime.now(UTC)
    lifetime = expires_delta or timedelta(minutes=settings.access_token_expire_minutes)
    # токен подписан, но не зашифрован, секреты внутрь не кладем
    payload = {"sub": subject, "role": role, "iat": now, "exp": now + lifetime}
    return jwt.encode(
        payload,
        settings.jwt_secret_key.get_secret_value(),
        algorithm=settings.jwt_algorithm,
    )


def decode_access_token(token: str, settings: Settings) -> TokenPayload:
    try:
        data = jwt.decode(
            token,
            settings.jwt_secret_key.get_secret_value(),
            # список алгоритмов задаем сами, чтобы не прошел alg=none
            algorithms=[settings.jwt_algorithm],
            options={"require": ["sub", "iat", "exp"]},
        )
        return TokenPayload.model_validate(data)
    except (jwt.InvalidTokenError, ValidationError) as exc:
        # наружу одна ошибка на все случаи, дальше из нее будет 401
        raise ValueError("invalid token") from exc
