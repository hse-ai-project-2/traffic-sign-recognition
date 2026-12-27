# здесь прописываем служебные маршруты: описание сервиса, проверка бд, список моделей

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.schemas import (
    ErrorResponse,
    HealthResponse,
    InfoResponse,
    ModelInfo,
    ModelsResponse,
)
from app.core.config import APP_DESCRIPTION, APP_NAME, APP_VERSION
from app.db.session import get_db
from app.service.inference import (
    CLS_MODEL_PATH,
    CROP_SIZE,
    DET_MODEL_PATH,
    DET_SIZE,
    RoadSignPipeline,
    get_pipeline,
)

router = APIRouter(tags=["system"])


@router.get("/info", summary="Информация о сервисе и моделях в нем")
def info(pipeline: Annotated[RoadSignPipeline, Depends(get_pipeline)]) -> InfoResponse:
    return InfoResponse(
        name=APP_NAME,
        version=APP_VERSION,
        description=APP_DESCRIPTION,
        detector=DET_MODEL_PATH.name,
        classifier=CLS_MODEL_PATH.name,
        classes_count=len(pipeline.class_names),
    )


@router.get(
    "/health",
    summary="Сервис и база данных в порядке",
    responses={status.HTTP_503_SERVICE_UNAVAILABLE: {"model": ErrorResponse}},
)
def health(db: Annotated[Session, Depends(get_db)]) -> HealthResponse:
    try:
        db.execute(select(1))
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is unavailable",
        ) from exc
    return HealthResponse()


@router.get("/models", summary="Какие используются модели")
def models() -> ModelsResponse:
    return ModelsResponse(
        models=[
            ModelInfo(
                task="detection",
                name="YOLO26s",
                file=DET_MODEL_PATH.name,
                input_size=DET_SIZE[0],
            ),
            ModelInfo(
                task="classification",
                name="ResNet-18",
                file=CLS_MODEL_PATH.name,
                input_size=CROP_SIZE[0],
            ),
        ]
    )
