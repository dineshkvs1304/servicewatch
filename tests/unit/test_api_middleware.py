from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError

from app.core.errors import register_error_handlers
from app.core.middleware import (
    request_context_middleware,
    resolve_request_id,
)
from app.services.operations_service import (
    calculate_availability,
)

middleware_test_app = FastAPI()

middleware_test_app.middleware("http")(request_context_middleware)

register_error_handlers(middleware_test_app)


@middleware_test_app.get("/success")
def successful_request() -> dict[str, str]:
    return {"status": "ok"}


@middleware_test_app.get("/database-error")
def database_error() -> None:
    raise SQLAlchemyError("Internal database details")


@middleware_test_app.get("/unexpected-error")
def unexpected_error() -> None:
    raise RuntimeError("Internal application details")


client = TestClient(
    middleware_test_app,
    raise_server_exceptions=False,
)


def test_generated_request_id() -> None:
    value = resolve_request_id(None)

    assert len(value) == 32
    assert UUID(value).hex == value


def test_valid_request_id() -> None:
    assert resolve_request_id("test-request-001") == "test-request-001"


@pytest.mark.parametrize(
    "value",
    [
        "",
        "invalid request",
        "x" * 65,
        "request/invalid",
        "request\ninvalid",
    ],
)
def test_invalid_request_id(value: str) -> None:
    result = resolve_request_id(value)

    assert UUID(result).hex == result


def test_response_contains_request_id() -> None:
    response = client.get("/success")

    assert response.status_code == 200
    assert "X-Request-ID" in response.headers


def test_response_contains_duration() -> None:
    response = client.get("/success")

    duration = float(response.headers["X-Response-Time-Ms"])

    assert duration >= 0


def test_client_request_id_preserved() -> None:
    response = client.get(
        "/success",
        headers={"X-Request-ID": "client-123"},
    )

    assert response.headers["X-Request-ID"] == "client-123"


def test_invalid_client_request_id_replaced() -> None:
    response = client.get(
        "/success",
        headers={"X-Request-ID": "invalid id"},
    )

    assert response.headers["X-Request-ID"] != "invalid id"


def test_request_ids_are_unique() -> None:
    first = client.get("/success")
    second = client.get("/success")

    assert first.headers["X-Request-ID"] != second.headers["X-Request-ID"]


def test_not_found_error() -> None:
    response = client.get("/unknown")

    assert response.status_code == 404
    assert response.json()["detail"] == "Not Found"
    assert "X-Request-ID" in response.headers


def test_database_error_is_sanitized() -> None:
    response = client.get("/database-error")

    assert response.status_code == 503

    assert response.json() == {
        "detail": "Database operation unavailable",
    }

    assert "X-Request-ID" in response.headers


def test_unexpected_error_is_sanitized() -> None:
    response = client.get("/unexpected-error")

    assert response.status_code == 500

    assert response.json() == {
        "detail": "Internal server error",
    }

    assert "X-Request-ID" in response.headers


@pytest.mark.parametrize(
    ("successful", "total", "expected"),
    [
        (100, 100, 100.0),
        (95, 100, 95.0),
        (0, 100, 0.0),
        (0, 0, None),
        (2, 3, 66.67),
    ],
)
def test_availability_calculation(
    successful: int,
    total: int,
    expected: float | None,
) -> None:
    assert calculate_availability(successful, total) == expected


def test_invalid_availability_counts() -> None:
    with pytest.raises(ValueError):
        calculate_availability(101, 100)
