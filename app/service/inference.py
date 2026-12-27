"""
Детекция и классификация дорожных знаков через ONNX Runtime.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
import onnxruntime as ort

SERVICE_DIR = Path(__file__).resolve().parent
# app/service/inference.py -> app/service -> app -> корень проекта
PROJECT_ROOT = SERVICE_DIR.parents[1]

MODELS_DIR = Path(os.getenv("MODELS_DIR", str(PROJECT_ROOT / "models")))

DET_MODEL_PATH = Path(
    os.getenv(
        "DET_MODEL_PATH",
        str(MODELS_DIR / "yolo26s_rtsd_det_1024.onnx"),
    )
)
CLS_MODEL_PATH = Path(
    os.getenv(
        "CLS_MODEL_PATH",
        str(MODELS_DIR / "resnet18_transfer_seed42.onnx"),
    )
)
CLASSES_PATH = Path(
    os.getenv(
        "CLASSES_PATH",
        str(SERVICE_DIR / "resnet18_classes.json"),
    )
)

DET_SIZE = (1024, 1024)
CROP_SIZE = (32, 32)
CONF_THRESHOLD = 0.25
CROP_MARGIN = 0.15


@dataclass(frozen=True)
class Prediction:
    """Один найденный дорожный знак."""

    x1: float
    y1: float
    x2: float
    y2: float
    label: str
    score: float
    detection_score: float


def _letterbox(
    image: np.ndarray,
    new_shape: tuple[int, int] = DET_SIZE,
) -> tuple[np.ndarray, float, tuple[float, float]]:
    """Приводит BGR-картинку к размеру детектора с серыми полями."""
    h, w = image.shape[:2]

    ratio = min(new_shape[0] / h, new_shape[1] / w)
    new_w = round(w * ratio)
    new_h = round(h * ratio)

    dw = (new_shape[1] - new_w) / 2.0
    dh = (new_shape[0] - new_h) / 2.0

    if (w, h) != (new_w, new_h):
        image = cv2.resize(
            image,
            (new_w, new_h),
            interpolation=cv2.INTER_LINEAR,
        )

    top = round(dh - 0.1)
    bottom = round(dh + 0.1)
    left = round(dw - 0.1)
    right = round(dw + 0.1)

    image = cv2.copyMakeBorder(
        image,
        top,
        bottom,
        left,
        right,
        cv2.BORDER_CONSTANT,
        value=(114, 114, 114),
    )

    rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    blob = rgb.astype(np.float32) / 255.0
    blob = blob.transpose(2, 0, 1)[np.newaxis, ...]
    blob = np.ascontiguousarray(blob, dtype=np.float32)

    return blob, ratio, (dw, dh)


def _extract_crops(
    image: np.ndarray,
    detection: np.ndarray,
    ratio: float,
    pad: tuple[float, float],
    conf_threshold: float = CONF_THRESHOLD,
    margin: float = CROP_MARGIN,
) -> tuple[np.ndarray, list[tuple[int, int, int, int]], np.ndarray]:
    """Фильтрует детекции и нарезает кропы 32x32 для классификатора."""
    pred = np.asarray(detection)[0]
    pred = pred[pred[:, 4] >= conf_threshold]

    empty_crops = np.zeros(
        (0, 3, CROP_SIZE[0], CROP_SIZE[1]),
        dtype=np.float32,
    )
    empty_scores = np.zeros((0,), dtype=np.float32)

    if pred.shape[0] == 0:
        return empty_crops, [], empty_scores

    boxes = pred[:, :4].astype(np.float32).copy()
    detection_scores = pred[:, 4].astype(np.float32)

    # Переводим координаты из letterbox обратно в исходное изображение
    dw, dh = pad
    boxes[:, [0, 2]] = (boxes[:, [0, 2]] - dw) / ratio
    boxes[:, [1, 3]] = (boxes[:, [1, 3]] - dh) / ratio

    # Добавляем запас вокруг каждого знака
    bw = boxes[:, 2] - boxes[:, 0]
    bh = boxes[:, 3] - boxes[:, 1]

    boxes[:, 0] -= margin * bw
    boxes[:, 2] += margin * bw
    boxes[:, 1] -= margin * bh
    boxes[:, 3] += margin * bh

    # Обрезаем по границам исходной картинки
    h0, w0 = image.shape[:2]
    boxes[:, [0, 2]] = np.clip(boxes[:, [0, 2]], 0, w0)
    boxes[:, [1, 3]] = np.clip(boxes[:, [1, 3]], 0, h0)

    crops: list[np.ndarray] = []
    meta: list[tuple[int, int, int, int]] = []
    scores: list[float] = []

    for i, (x1, y1, x2, y2) in enumerate(boxes):
        x1i = round(float(x1))
        y1i = round(float(y1))
        x2i = round(float(x2))
        y2i = round(float(y2))

        if x2i <= x1i or y2i <= y1i:
            continue

        crop = image[y1i:y2i, x1i:x2i]
        crop = cv2.resize(crop, CROP_SIZE, interpolation=cv2.INTER_LANCZOS4)
        crop = cv2.cvtColor(crop, cv2.COLOR_BGR2RGB)
        crop = crop.astype(np.float32) / 255.0

        crops.append(crop)
        meta.append((x1i, y1i, x2i, y2i))
        scores.append(float(detection_scores[i]))

    if not crops:
        return empty_crops, [], empty_scores

    blob = np.stack(crops, axis=0)
    blob = blob.transpose(0, 3, 1, 2)
    blob = np.ascontiguousarray(blob, dtype=np.float32)

    return blob, meta, np.asarray(scores, dtype=np.float32)


def _draw(image: np.ndarray, predictions: list[Prediction]) -> np.ndarray:
    """Рисует рамки и подписи на копии изображения."""
    vis = image.copy()
    height, width = vis.shape[:2]

    for prediction in predictions:
        x1 = int(prediction.x1)
        y1 = int(prediction.y1)
        x2 = int(prediction.x2)
        y2 = int(prediction.y2)

        cv2.rectangle(vis, (x1, y1), (x2, y2), (0, 255, 0), 2)

        text = f"{prediction.label} {prediction.score:.2f}"
        font_scale = 0.6
        thickness = 2

        (text_w, text_h), _ = cv2.getTextSize(
            text,
            cv2.FONT_HERSHEY_SIMPLEX,
            font_scale,
            thickness,
        )

        text_x = max(0, min(x1, width - text_w - 1))
        text_y = y1 - 6
        if text_y - text_h < 0:
            text_y = min(height - 1, y2 + text_h + 6)

        cv2.putText(
            vis,
            text,
            (text_x, text_y),
            cv2.FONT_HERSHEY_SIMPLEX,
            font_scale,
            (0, 255, 0),
            thickness,
        )

    return vis


class RoadSignPipeline:
    """Детектор и классификатор, загруженные один раз."""

    def __init__(self) -> None:
        for path in (DET_MODEL_PATH, CLS_MODEL_PATH, CLASSES_PATH):
            if not path.is_file():
                raise FileNotFoundError(f"Не найден файл: {path}")

        with CLASSES_PATH.open(encoding="utf-8") as file:
            self.class_names: list[str] = json.load(file)

        available = ort.get_available_providers()
        providers = [
            provider
            for provider in (
                "CUDAExecutionProvider",
                "CPUExecutionProvider",
            )
            if provider in available
        ]
        if not providers:
            providers = ["CPUExecutionProvider"]

        self.det_session = ort.InferenceSession(
            str(DET_MODEL_PATH),
            providers=providers,
        )
        self.cls_session = ort.InferenceSession(
            str(CLS_MODEL_PATH),
            providers=providers,
        )

        self.det_input = self.det_session.get_inputs()[0].name
        self.cls_input = self.cls_session.get_inputs()[0].name

    @staticmethod
    def _softmax(logits: np.ndarray) -> np.ndarray:
        shifted = logits - logits.max(axis=1, keepdims=True)
        exp = np.exp(shifted)
        return np.asarray(exp / exp.sum(axis=1, keepdims=True), dtype=np.float32)

    def _classify(self, crops: np.ndarray) -> np.ndarray:
        logits = self.cls_session.run(
            None,
            {self.cls_input: crops},
        )[0]
        return self._softmax(np.asarray(logits, dtype=np.float32))

    def predict(
        self,
        image: np.ndarray,
    ) -> tuple[np.ndarray, list[Prediction]]:
        """BGR-картинка -> размеченная BGR-картинка и список предсказаний."""
        if image.ndim != 3 or image.shape[2] != 3:
            raise ValueError("Ожидается BGR-изображение формы (H, W, 3)")

        if image.size == 0:
            raise ValueError("Пустое изображение")

        blob, ratio, pad = _letterbox(image)

        detection = self.det_session.run(
            None,
            {self.det_input: blob},
        )[0]

        crops, boxes, detection_scores = _extract_crops(
            image,
            detection,
            ratio,
            pad,
        )

        if crops.shape[0] == 0:
            return image.copy(), []

        probabilities = self._classify(crops)

        predictions: list[Prediction] = []

        for box, det_score, probs in zip(
            boxes,
            detection_scores,
            probabilities,
            strict=True,
        ):
            class_index = int(np.argmax(probs))

            predictions.append(
                Prediction(
                    x1=float(box[0]),
                    y1=float(box[1]),
                    x2=float(box[2]),
                    y2=float(box[3]),
                    label=self.class_names[class_index],
                    score=float(probs[class_index]),
                    detection_score=float(det_score),
                )
            )

        return _draw(image, predictions), predictions


@lru_cache(maxsize=1)
def get_pipeline() -> RoadSignPipeline:
    """Создаёт пайплайн при первом обращении и переиспользует дальше."""
    return RoadSignPipeline()


def predict_image_bytes(
    data: bytes,
) -> tuple[bytes, list[Prediction]]:
    """Байты картинки -> байты JPEG с разметкой и список предсказаний."""
    image = cv2.imdecode(
        np.frombuffer(data, dtype=np.uint8),
        cv2.IMREAD_COLOR,
    )
    if image is None:
        raise ValueError("Не удалось прочитать изображение")

    annotated, predictions = get_pipeline().predict(image)

    ok, encoded = cv2.imencode(
        ".jpg",
        annotated,
        [cv2.IMWRITE_JPEG_QUALITY, 95],
    )
    if not ok:
        raise RuntimeError("Не удалось закодировать изображение")

    return encoded.tobytes(), predictions


def _main() -> None:
    import sys

    if len(sys.argv) != 3:
        raise SystemExit("Использование: python -m app.service.inference input.jpg output.jpg")

    source = Path(sys.argv[1])
    target = Path(sys.argv[2])

    output, predictions = predict_image_bytes(source.read_bytes())
    target.write_bytes(output)

    print(f"Найдено знаков: {len(predictions)}")


if __name__ == "__main__":
    _main()
