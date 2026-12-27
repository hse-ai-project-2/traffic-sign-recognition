# тестим служебные маршруты

from fastapi.testclient import TestClient

from app.core.config import APP_NAME, APP_VERSION


def test_info(client: TestClient) -> None:
    response = client.get("/info")
    assert response.status_code == 200
    body = response.json()
    assert body["name"] == APP_NAME
    assert body["version"] == APP_VERSION
    # столько классов указали в заглушке
    assert body["classes_count"] == 3


def test_health(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "connected"}


def test_models(client: TestClient) -> None:
    response = client.get("/models")
    assert response.status_code == 200
    tasks = [item["task"] for item in response.json()["models"]]
    assert tasks == ["detection", "classification"]
