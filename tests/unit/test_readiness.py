from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_readiness_when_database_is_available() -> None:
    with patch(
        "app.db.session.check_database",
        return_value=True,
    ):
        response = client.get("/ready")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "database": "connected",
    }


def test_readiness_when_database_is_unavailable() -> None:
    with patch(
        "app.db.session.check_database",
        return_value=False,
    ):
        response = client.get("/ready")

    assert response.status_code == 503
    assert response.json() == {
        "status": "unavailable",
        "database": "disconnected",
    }
