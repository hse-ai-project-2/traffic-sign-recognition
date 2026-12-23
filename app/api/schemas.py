# тут укажем что наш сервис будет принимать и отдавать - по этим классам fastapi делает /docs

from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ErrorResponse(BaseModel):
    detail: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"


class InfoResponse(BaseModel):
    name: str
    version: str
    description: str
    detector: str
    classifier: str
    classes_count: int


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    database: Literal["connected"] = "connected"


class ModelInfo(BaseModel):
    task: Literal["detection", "classification"]
    name: str
    file: str
    input_size: int = Field(description="сторона квадратного входа модели в пикселях")


class ModelsResponse(BaseModel):
    models: list[ModelInfo]


class DetectionOut(BaseModel):
    # координаты исходной картинки в пикселях 
    x1: float
    y1: float
    x2: float
    y2: float
    label: str = Field(description="номер дорожного знака по ПДД или other")
    score: float = Field(description="уверенность классификатора, от 0 до 1")
    detection_score: float = Field(description="уверенность детектора, от 0 до 1")


class ForwardResponse(BaseModel):
    id: int = Field(description="номер записи в истории")
    image_width: int
    image_height: int
    duration_ms: float
    detections: list[DetectionOut]


class HistoryItem(BaseModel):
    # собирается прям из объекта PredictionLog
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    user_id: int | None
    status_code: int
    duration_ms: float
    image_bytes: int
    image_width: int | None
    image_height: int | None
    detections: list[DetectionOut]

    @field_validator("created_at")
    @classmethod
    def add_utc(cls, value: datetime) -> datetime:
        # часовой пояс в utc чтобы у sqlite он не терялся 
        return value if value.tzinfo else value.replace(tzinfo=UTC)


class HistoryResponse(BaseModel):
    total: int
    items: list[HistoryItem]


class DurationStats(BaseModel):
    mean: float
    p50: float
    p95: float
    p99: float


class ImageStats(BaseModel):
    mean_bytes: float
    mean_width: float
    mean_height: float


class StatsResponse(BaseModel):
    total_requests: int
    successful_requests: int
    failed_requests: int
    # пока в истории нет запросов тут пусто
    duration_ms: DurationStats | None
    image: ImageStats | None


class DeleteHistoryResponse(BaseModel):
    deleted_count: int
