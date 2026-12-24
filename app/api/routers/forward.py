# распознавание дорожных знаков на изображении

import time
from typing import Annotated

import cv2
import numpy as np
from fastapi import APIRouter, Depends, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.schemas import DetectionOut, ErrorResponse, ForwardResponse
from app.core.config import Settings, get_settings
from app.db.models import User
from app.db.session import get_db
from app.service.history import add_log, to_detection
from app.service.inference import RoadSignPipeline, get_pipeline

router = APIRouter(tags=["inference"])


def _fail(
    db: Session,
    user: User,
    started: float,
    status_code: int,
    detail: str,
    image_bytes: int,
) -> HTTPException:
    # ошибки тоже пишем в историю, потом их будет видно в /stats
    add_log(
        db,
        user_id=user.id,
        status_code=status_code,
        duration_ms=(time.perf_counter() - started) * 1000,
        image_bytes=image_bytes,
    )
    return HTTPException(status_code=status_code, detail=detail)


@router.post(
    "/forward",
    summary="Найти и распознать дорожные знаки на картинке",
    responses={
        status.HTTP_400_BAD_REQUEST: {"model": ErrorResponse},
        status.HTTP_401_UNAUTHORIZED: {"model": ErrorResponse},
        status.HTTP_413_CONTENT_TOO_LARGE: {"model": ErrorResponse},
        status.HTTP_500_INTERNAL_SERVER_ERROR: {"model": ErrorResponse},
    },
)
def forward(
    image: UploadFile,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    pipeline: Annotated[RoadSignPipeline, Depends(get_pipeline)],
) -> ForwardResponse:
    started = time.perf_counter()
    max_bytes = settings.max_upload_mb * 1024 * 1024

    # читаем на 1 байт больше лимита, чтобы точно подтвердить, что файл слишком большой
    data = image.file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise _fail(
            db, user, started, status.HTTP_413_CONTENT_TOO_LARGE, "Image is too large", len(data)
        )
    # проверяем отдельно, так как imdecode на пустых данных упадет
    if not data:
        raise _fail(db, user, started, status.HTTP_400_BAD_REQUEST, "Empty file", 0)

    frame = cv2.imdecode(np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_COLOR)
    if frame is None:
        raise _fail(db, user, started, status.HTTP_400_BAD_REQUEST, "Not an image", len(data))

    try:
        _, predictions = pipeline.predict(frame)
    except Exception as exc:
        raise _fail(
            db, user, started, status.HTTP_500_INTERNAL_SERVER_ERROR, "Model failed", len(data)
        ) from exc

    height, width = frame.shape[:2]
    detections = [to_detection(prediction) for prediction in predictions]
    duration_ms = (time.perf_counter() - started) * 1000
    log = add_log(
        db,
        user_id=user.id,
        status_code=status.HTTP_200_OK,
        duration_ms=duration_ms,
        image_bytes=len(data),
        image_width=width,
        image_height=height,
        detections=detections,
    )
    return ForwardResponse(
        id=log.id,
        image_width=width,
        image_height=height,
        duration_ms=duration_ms,
        detections=[DetectionOut.model_validate(item) for item in detections],
    )
