"""Точка входа FastAPI-приложения."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.routers import forward, system
from app.core.config import APP_DESCRIPTION, APP_NAME, APP_VERSION
from app.service.inference import get_pipeline


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    # Ключевая точка: ONNX-сессии загружаются один раз до приёма запросов.
    get_pipeline()
    yield


app = FastAPI(
    title=APP_NAME,
    version=APP_VERSION,
    description=APP_DESCRIPTION,
    lifespan=lifespan,
    openapi_tags=[
        {"name": "system", "description": "Служебные маршруты сервиса."},
        {"name": "inference", "description": "Детекция и классификация знаков."},
    ],
)

app.include_router(system.router)
app.include_router(forward.router)
