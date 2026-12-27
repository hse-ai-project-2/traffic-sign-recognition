# проверяем POST /forward

from collections.abc import Callable

from fastapi.testclient import TestClient
from httpx import Response

Forward = Callable[..., Response]


def test_forward_without_token_is_401(client: TestClient, image_bytes: bytes) -> None:
    response = client.post("/forward", files={"image": ("a.jpg", image_bytes, "image/jpeg")})
    assert response.status_code == 401


def test_forward_without_file_is_422(client: TestClient, user_headers: dict[str, str]) -> None:
    assert client.post("/forward", headers=user_headers).status_code == 422


def test_forward_ok(forward: Forward, user_headers: dict[str, str]) -> None:
    response = forward(user_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["image_width"] == 60
    assert body["image_height"] == 40
    assert len(body["detections"]) == 1
    assert body["detections"][0]["label"] == "2_1"


def test_forward_not_an_image_is_400(forward: Forward, user_headers: dict[str, str]) -> None:
    response = forward(user_headers, b"just some text")
    assert response.status_code == 400
    assert response.json()["detail"] == "Not an image"
