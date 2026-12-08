from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_endpoint() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_application_metadata() -> None:
    response = client.get("/")

    assert response.status_code == 200
    assert response.json() == {
        "name": "ServiceWatch",
        "version": "0.1.0",
    }


def test_api_documentation() -> None:
    response = client.get("/docs")

    assert response.status_code == 200


def test_unknown_endpoint() -> None:
    response = client.get("/unknown")

    assert response.status_code == 404
