from collections.abc import Iterator
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.core.security import hash_password
from app.core.security_config import SecuritySettings
from app.main import app

pytestmark = pytest.mark.integration

OPERATOR_PASSWORD = "test-operator-password"
VIEWER_PASSWORD = "test-viewer-password"

client = TestClient(app)


@pytest.fixture(scope="module")
def authenticated_settings() -> SecuritySettings:
    return SecuritySettings(
        enabled=True,
        operator_username="operator",
        operator_password_hash=SecretStr(hash_password(OPERATOR_PASSWORD)),
        viewer_username="viewer",
        viewer_password_hash=SecretStr(hash_password(VIEWER_PASSWORD)),
    )


@pytest.fixture(autouse=True)
def enforce_authentication(
    isolated_test_security: None,
    authenticated_settings: SecuritySettings,
) -> Iterator[None]:
    with patch(
        "app.core.security_middleware.get_security_settings",
        return_value=authenticated_settings,
    ):
        yield


@pytest.mark.parametrize(
    "path",
    [
        "/",
        "/health",
        "/ready",
    ],
)
def test_public_endpoints(path: str) -> None:
    response = client.get(path)

    assert response.status_code == 200


@pytest.mark.parametrize(
    "path",
    [
        "/dashboard",
        "/docs",
        "/openapi.json",
        "/api/v1/services",
        "/api/v1/incidents",
        "/api/v1/operations/overview",
        "/api/v1/recovery/attempts",
        "/api/v1/deployments",
        "/static/js/dashboard.js",
    ],
)
def test_protected_endpoints(path: str) -> None:
    response = client.get(path)

    assert response.status_code == 401
    assert "WWW-Authenticate" in response.headers


def test_invalid_credentials() -> None:
    response = client.get(
        "/dashboard",
        auth=("operator", "incorrect"),
    )

    assert response.status_code == 401


def test_operator_dashboard_access() -> None:
    response = client.get(
        "/dashboard",
        auth=("operator", OPERATOR_PASSWORD),
    )

    assert response.status_code == 200
    assert "ServiceWatch" in response.text


def test_viewer_dashboard_access() -> None:
    response = client.get(
        "/dashboard",
        auth=("viewer", VIEWER_PASSWORD),
    )

    assert response.status_code == 200


def test_viewer_read_access() -> None:
    response = client.get(
        "/api/v1/services",
        auth=("viewer", VIEWER_PASSWORD),
    )

    assert response.status_code == 200


def test_viewer_cannot_acknowledge() -> None:
    response = client.post(
        "/api/v1/incidents/999999/acknowledge",
        auth=("viewer", VIEWER_PASSWORD),
        json={"actor": "viewer"},
    )

    assert response.status_code == 403


def test_operator_reaches_incident_handler() -> None:
    response = client.post(
        "/api/v1/incidents/999999/acknowledge",
        auth=("operator", OPERATOR_PASSWORD),
        json={"actor": "operator"},
    )

    assert response.status_code == 404


def test_cross_origin_modification_rejected() -> None:
    response = client.post(
        "/api/v1/incidents/999999/acknowledge",
        auth=("operator", OPERATOR_PASSWORD),
        headers={
            "Origin": "https://untrusted.example",
        },
        json={"actor": "operator"},
    )

    assert response.status_code == 403


def test_cross_site_modification_rejected() -> None:
    response = client.post(
        "/api/v1/incidents/999999/acknowledge",
        auth=("operator", OPERATOR_PASSWORD),
        headers={
            "Sec-Fetch-Site": "cross-site",
        },
        json={"actor": "operator"},
    )

    assert response.status_code == 403


def test_non_json_modification_rejected() -> None:
    response = client.post(
        "/api/v1/incidents/999999/acknowledge",
        auth=("operator", OPERATOR_PASSWORD),
        data={"actor": "operator"},
    )

    assert response.status_code == 403


def test_trusted_origin_allowed() -> None:
    response = client.post(
        "/api/v1/incidents/999999/acknowledge",
        auth=("operator", OPERATOR_PASSWORD),
        headers={
            "Origin": "http://localhost:8000",
        },
        json={"actor": "operator"},
    )

    assert response.status_code == 404


def test_security_headers() -> None:
    response = client.get(
        "/dashboard",
        auth=("operator", OPERATOR_PASSWORD),
    )

    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["Referrer-Policy"] == "no-referrer"
    assert "Content-Security-Policy" in response.headers
    assert response.headers["Cache-Control"] == "no-store"


def test_rejected_request_has_correlation_id() -> None:
    response = client.get("/dashboard")

    assert response.status_code == 401
    assert "X-Request-ID" in response.headers


def test_protected_api_cache_policy() -> None:
    response = client.get(
        "/api/v1/services",
        auth=("operator", OPERATOR_PASSWORD),
    )

    assert response.headers["Cache-Control"] == "no-store"
