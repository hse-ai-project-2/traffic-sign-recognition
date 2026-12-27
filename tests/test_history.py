# проверяем историю, статистику и очистку логов

from collections.abc import Callable

from fastapi.testclient import TestClient
from httpx import Response

Forward = Callable[..., Response]


def test_history_after_forward(
    client: TestClient, forward: Forward, user_headers: dict[str, str]
) -> None:
    assert forward(user_headers).status_code == 200
    body = client.get("/history", headers=user_headers).json()
    assert body["total"] == 1
    assert body["items"][0]["status_code"] == 200
    assert body["items"][0]["detections"][0]["label"] == "2_1"


def test_stats_after_requests(
    client: TestClient, forward: Forward, user_headers: dict[str, str]
) -> None:
    forward(user_headers)
    forward(user_headers, b"just some text")
    body = client.get("/stats", headers=user_headers).json()
    assert body["total_requests"] == 2
    assert body["successful_requests"] == 1
    assert body["failed_requests"] == 1
    assert body["duration_ms"]["p50"] > 0
    assert body["image"]["mean_width"] == 60


def test_delete_history_roles(
    client: TestClient,
    forward: Forward,
    user_headers: dict[str, str],
    admin_headers: dict[str, str],
) -> None:
    forward(user_headers)

    assert client.delete("/history", headers=user_headers).status_code == 403

    response = client.delete("/history", headers=admin_headers)
    assert response.status_code == 200
    assert response.json() == {"deleted_count": 1}
    assert client.get("/history", headers=user_headers).json()["total"] == 0
