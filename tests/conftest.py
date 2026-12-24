# общие фикстуры: бд в памяти, заглушка вместо модели, токены

from collections.abc import Callable, Iterator

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.engine.interfaces import DBAPIConnection
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings, get_settings
from app.db import models  # noqa: F401  нужен, чтобы таблицы попали в Base
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.service.inference import Prediction, get_pipeline
from app.service.users import seed_users


class FakePipeline:
    # заглушка вместо настоящей модели, чтобы ускорить тесты
    class_names = ["1_1", "2_1", "other"]

    def predict(self, frame: np.ndarray) -> tuple[np.ndarray, list[Prediction]]:
        prediction = Prediction(
            x1=1.0, y1=2.0, x2=30.0, y2=40.0, label="2_1", score=0.99, detection_score=0.9
        )
        return frame, [prediction]


@pytest.fixture
def settings() -> Settings:
    # чтобы тесты не читали наш настоящий .env пишем _env_file=None, 
    return Settings(
        _env_file=None,
        database_url="sqlite:///:memory:",
        jwt_secret_key="test-secret-key-for-tests-only-0123456789",
        admin_password="admin-test-pass",
        user_password="user-test-pass",
    )


@pytest.fixture
def engine() -> Iterator[Engine]:
    # StaticPool держит одно соединение - иначе каждый поток увидит пустую бд
    test_engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(test_engine, "connect")
    def enable_foreign_keys(dbapi_connection: DBAPIConnection, _record: object) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(test_engine)
    yield test_engine
    test_engine.dispose()


@pytest.fixture
def client(engine: Engine, settings: Settings) -> Iterator[TestClient]:
    session_factory = sessionmaker(engine)

    def override_get_db() -> Iterator[Session]:
        with session_factory() as session:
            yield session

    with session_factory() as session:
        seed_users(session, settings)

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_pipeline] = FakePipeline
    # без with, чтобы lifespan не грузил настоящие модели
    yield TestClient(app)
    app.dependency_overrides.clear()


def login(client: TestClient, username: str, password: str) -> dict[str, str]:
    response = client.post("/auth/token", data={"username": username, "password": password})
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
def user_headers(client: TestClient, settings: Settings) -> dict[str, str]:
    return login(client, "user", settings.user_password.get_secret_value())


@pytest.fixture
def admin_headers(client: TestClient, settings: Settings) -> dict[str, str]:
    return login(client, "admin", settings.admin_password.get_secret_value())


@pytest.fixture
def image_bytes() -> bytes:
    # проверяем на черной картинка 60x40
    ok, encoded = cv2.imencode(".jpg", np.zeros((40, 60, 3), dtype=np.uint8))
    assert ok
    return encoded.tobytes()


@pytest.fixture
def forward(client: TestClient, image_bytes: bytes) -> Callable[..., Response]:
    def send(headers: dict[str, str], data: bytes | None = None) -> Response:
        payload = image_bytes if data is None else data
        return client.post(
            "/forward",
            files={"image": ("test.jpg", payload, "image/jpeg")},
            headers=headers,
        )

    return send
