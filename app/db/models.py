# таблицы бд

from datetime import UTC, datetime
from typing import TypedDict

from sqlalchemy import JSON, CheckConstraint, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Detection(TypedDict):
    # один найденный дорожный знак, поля как в Prediction из inference.py
    x1: float
    y1: float
    x2: float
    y2: float
    label: str
    score: float
    detection_score: float


def utc_now() -> datetime:
    return datetime.now(UTC)


class User(Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint("role IN ('admin', 'user')", name="role_valid"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True)
    # только хеш, сам пароль не храним
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(16))


class PredictionLog(Base):
    # история вызовов /forward, по ней же считаем /stats
    __tablename__ = "prediction_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, index=True
    )
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    # неудачные запросы мы тоже записываем, поэтому делаем код ответа
    status_code: Mapped[int]
    duration_ms: Mapped[float]
    image_bytes: Mapped[int]
    # пустые размеры, если вдруг изображение не удалось прочитать
    image_width: Mapped[int | None]
    image_height: Mapped[int | None]
    detections: Mapped[list[Detection]] = mapped_column(JSON, default=list)
