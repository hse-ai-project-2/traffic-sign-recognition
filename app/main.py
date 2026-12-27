"""Точка входа FastAPI-приложения."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy.orm import Session

from app.api.routers import auth, forward, history, system
from app.core.config import APP_DESCRIPTION, APP_NAME, APP_VERSION, get_settings
from app.db.session import get_engine
from app.service.inference import get_pipeline
from app.service.users import seed_users


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    # ONNX сессии загружаются один раз до приема запросов.
    get_pipeline()
    # таблицы бд уже должны быть доступны, создаются через alembic upgrade head
    with Session(get_engine()) as db:
        seed_users(db, get_settings())
    yield


app = FastAPI(
    title=APP_NAME,
    version=APP_VERSION,
    description=APP_DESCRIPTION,
    lifespan=lifespan,
    openapi_tags=[
        {"name": "system", "description": "Служебные маршруты сервиса."},
        {"name": "auth", "description": "Вход и выдача токена."},
        {"name": "inference", "description": "Детекция и классификация дорожных знаков."},
        {"name": "history", "description": "История вызовов, статистика и очистка."},
    ],
)

app.include_router(system.router)
app.include_router(auth.router)
app.include_router(forward.router)
app.include_router(history.router)
