# запись и чтение истории вызовов

from typing import Any, cast

from sqlalchemy import CursorResult, delete, func, select
from sqlalchemy.orm import Session

from app.db.models import Detection, PredictionLog
from app.service.inference import Prediction


def to_detection(prediction: Prediction) -> Detection:
    return Detection(
        x1=prediction.x1,
        y1=prediction.y1,
        x2=prediction.x2,
        y2=prediction.y2,
        label=prediction.label,
        score=prediction.score,
        detection_score=prediction.detection_score,
    )


def add_log(
    db: Session,
    *,
    user_id: int,
    status_code: int,
    duration_ms: float,
    image_bytes: int,
    image_width: int | None = None,
    image_height: int | None = None,
    detections: list[Detection] | None = None,
) -> PredictionLog:
    log = PredictionLog(
        user_id=user_id,
        status_code=status_code,
        duration_ms=duration_ms,
        image_bytes=image_bytes,
        image_width=image_width,
        image_height=image_height,
        detections=detections or [],
    )
    db.add(log)
    db.commit()
    return log


def list_logs(db: Session, limit: int, offset: int) -> tuple[int, list[PredictionLog]]:
    total = db.scalar(select(func.count()).select_from(PredictionLog)) or 0
    # сначала самые свежие
    query = select(PredictionLog).order_by(PredictionLog.id.desc()).limit(limit).offset(offset)
    return total, list(db.scalars(query))


def clear_logs(db: Session) -> int:
    # только в CursorResult есть rowcount
    result = cast("CursorResult[Any]", db.execute(delete(PredictionLog)))
    db.commit()
    return int(result.rowcount or 0)
