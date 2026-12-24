# пользователи - тут создаем admin и user и проверяем логин

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import hash_password, verify_password
from app.db.models import User

# делаем хеш для того случая когда логина нет, чтобы ответ шел за то же время
_DUMMY_HASH = hash_password("dummy-password")


def seed_users(db: Session, settings: Settings) -> None:
    # вызываем при старте, так как это не миграция, а заполнение данными
    accounts = (
        ("admin", settings.admin_password),
        ("user", settings.user_password),
    )
    for username, password in accounts:
        exists = db.scalar(select(User.id).where(User.username == username))
        if exists is None:
            # логин и роль делаем одинаковыми
            db.add(
                User(
                    username=username,
                    password_hash=hash_password(password.get_secret_value()),
                    role=username,
                )
            )
    db.commit()


def authenticate_user(db: Session, username: str, password: str) -> User | None:
    user = db.scalar(select(User).where(User.username == username))
    if user is None:
        verify_password(password, _DUMMY_HASH)
        return None
    if not verify_password(password, user.password_hash):
        return None
    return user
