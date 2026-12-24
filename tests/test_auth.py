# тестируем авторизацию и защиту токеном

from datetime import UTC, datetime, timedelta

import jwt
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.security import create_access_token


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_login_ok(client: TestClient, settings: Settings) -> None:
    response = client.post(
        "/auth/token",
        data={"username": "user", "password": settings.user_password.get_secret_value()},
    )
    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"
    assert response.json()["access_token"]


def test_login_wrong_password(client: TestClient) -> None:
    response = client.post("/auth/token", data={"username": "user", "password": "wrong-pass"})
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_login_without_fields_is_422(client: TestClient) -> None:
    assert client.post("/auth/token").status_code == 422


def test_no_token_is_401(client: TestClient) -> None:
    response = client.get("/history")
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_expired_token_is_401(client: TestClient, settings: Settings) -> None:
    token = create_access_token("user", "user", settings, expires_delta=timedelta(minutes=-5))
    assert client.get("/history", headers=bearer(token)).status_code == 401


def test_alg_none_token_is_401(client: TestClient) -> None:
    now = datetime.now(UTC)
    payload = {"sub": "admin", "role": "admin", "iat": now, "exp": now + timedelta(minutes=5)}
    # если токен без подписи, то сервис должен его зареджектить
    token = jwt.encode(payload, None, algorithm="none")
    assert client.get("/history", headers=bearer(token)).status_code == 401
