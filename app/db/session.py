# подключение к бд и сессии

from collections.abc import Iterator
from functools import lru_cache
from pathlib import Path

from sqlalchemy import Engine, create_engine, event, make_url
from sqlalchemy.engine.interfaces import DBAPIConnection
from sqlalchemy.orm import Session

from app.core.config import get_settings


def _enable_foreign_keys(connection: DBAPIConnection, _record: object) -> None:
    # sqlite по умолчанию не проверяет внешние ключи
    cursor = connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def make_engine(url: str) -> Engine:
    parsed = make_url(url)
    # для postgres особых настроек не нужно
    if parsed.get_backend_name() != "sqlite":
        return create_engine(url, pool_pre_ping=True)

    # папку под файл бд sqlite сам создать не могет
    if parsed.database and parsed.database != ":memory:":
        Path(parsed.database).parent.mkdir(parents=True, exist_ok=True)

    # fastapi работает в нескольких потоках, для sqlite надо это разрешить
    engine = create_engine(url, connect_args={"check_same_thread": False})
    event.listen(engine, "connect", _enable_foreign_keys)
    return engine


@lru_cache
def get_engine() -> Engine:
    return make_engine(get_settings().database_url)


def get_db() -> Iterator[Session]:
    # на каждый запрос своя сессия, закроется сама
    with Session(get_engine()) as session:
        yield session
