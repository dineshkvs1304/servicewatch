from collections.abc import Generator
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db.session import SessionLocal, get_db
from app.main import app
from app.models import (
    AuditLog,
    HealthCheck,
    Host,
    Service,
    SystemMetric,
)

pytestmark = pytest.mark.integration


@pytest.fixture
def operational_client() -> Generator[
    tuple[TestClient, int, int, str],
    None,
    None,
]:
    with SessionLocal() as session:
        marker = uuid4().hex
        now = datetime.now(UTC)

        host = Host(
            hostname=f"operations-test-{marker}",
            address="127.0.0.1",
            operating_system="Linux",
            enabled=True,
        )

        session.add(host)
        session.flush()

        service = Service(
            host_id=host.id,
            name=f"test-service-{marker}",
            unit_name="test.service",
            check_type="http",
            target="http://127.0.0.1",
            port=80,
            enabled=True,
            auto_recover=False,
            status="healthy",
        )

        session.add(service)
        session.flush()

        for index in range(10):
            session.add(
                HealthCheck(
                    service_id=service.id,
                    check_type="http",
                    success=index < 8,
                    latency_ms=10.0,
                    message="Test check",
                    checked_at=now - timedelta(minutes=index),
                )
            )

        session.add(
            HealthCheck(
                service_id=service.id,
                check_type="http",
                success=False,
                checked_at=now - timedelta(days=8),
            )
        )

        session.add(
            HealthCheck(
                service_id=service.id,
                check_type="tcp",
                success=False,
                checked_at=now,
            )
        )

        for index in range(5):
            session.add(
                SystemMetric(
                    host_id=host.id,
                    cpu_percent=float(index * 10),
                    memory_percent=40.0,
                    disk_percent=20.0,
                    load_average=0.5,
                    uptime_seconds=1000.0,
                    recorded_at=now - timedelta(minutes=index),
                )
            )

        for index in range(3):
            session.add(
                AuditLog(
                    actor="operations-test",
                    action=f"test.event.{index}",
                    resource_type=marker,
                    resource_id=str(service.id),
                    outcome="success",
                    details={},
                )
            )

        session.flush()

        def override_database() -> Generator[
            Session,
            None,
            None,
        ]:
            yield session

        app.dependency_overrides[get_db] = override_database

        try:
            with TestClient(app) as client:
                yield (
                    client,
                    host.id,
                    service.id,
                    marker,
                )

        finally:
            app.dependency_overrides.pop(
                get_db,
                None,
            )

            session.rollback()


def test_infrastructure_overview(
    operational_client: tuple[TestClient, int, int, str],
) -> None:
    client, host_id, _, _ = operational_client

    response = client.get("/api/v1/operations/overview")

    assert response.status_code == 200

    payload = response.json()

    assert payload["total_hosts"] >= 1
    assert payload["stored_metrics"] >= 5

    assert any(metric["host_id"] == host_id for metric in payload["latest_metrics"])


def test_host_inventory(
    operational_client: tuple[TestClient, int, int, str],
) -> None:
    client, host_id, _, _ = operational_client

    response = client.get("/api/v1/operations/hosts")

    assert response.status_code == 200

    host = next(item for item in response.json() if item["id"] == host_id)

    assert host["service_count"] == 1
    assert host["enabled_service_count"] == 1


def test_service_availability(
    operational_client: tuple[TestClient, int, int, str],
) -> None:
    client, _, service_id, _ = operational_client

    response = client.get("/api/v1/operations/availability?hours=24")

    assert response.status_code == 200

    service = next(item for item in response.json()["services"] if item["service_id"] == service_id)

    assert service["total_checks"] == 10
    assert service["successful_checks"] == 8
    assert service["failed_checks"] == 2
    assert service["availability_percent"] == 80.0


def test_metric_trends(
    operational_client: tuple[TestClient, int, int, str],
) -> None:
    client, host_id, _, _ = operational_client

    response = client.get(f"/api/v1/operations/hosts/{host_id}/trends?hours=24&limit=3")

    assert response.status_code == 200

    payload = response.json()

    assert payload["total_records"] == 5
    assert payload["returned_records"] == 3
    assert payload["average_cpu_percent"] == 20.0
    assert payload["peak_cpu_percent"] == 40.0

    timestamps = [point["recorded_at"] for point in payload["points"]]

    assert timestamps == sorted(timestamps)


def test_timeline_pagination(
    operational_client: tuple[TestClient, int, int, str],
) -> None:
    client, _, _, marker = operational_client

    response = client.get(
        "/api/v1/operations/timeline",
        params={
            "resource_type": marker,
            "limit": 2,
            "offset": 0,
        },
    )

    assert response.status_code == 200

    payload = response.json()

    assert payload["total"] == 3
    assert len(payload["items"]) == 2
    assert payload["has_more"] is True


def test_timeline_last_page(
    operational_client: tuple[TestClient, int, int, str],
) -> None:
    client, _, _, marker = operational_client

    response = client.get(
        "/api/v1/operations/timeline",
        params={
            "resource_type": marker,
            "limit": 2,
            "offset": 2,
        },
    )

    assert response.status_code == 200

    payload = response.json()

    assert len(payload["items"]) == 1
    assert payload["has_more"] is False


def test_timeline_outcome_filter(
    operational_client: tuple[TestClient, int, int, str],
) -> None:
    client, _, _, marker = operational_client

    response = client.get(
        "/api/v1/operations/timeline",
        params={
            "resource_type": marker,
            "outcome": "failure",
        },
    )

    assert response.status_code == 200
    assert response.json()["total"] == 0


def test_health_history_pagination(
    operational_client: tuple[TestClient, int, int, str],
) -> None:
    client, _, service_id, _ = operational_client

    response = client.get(
        f"/api/v1/operations/services/{service_id}/checks",
        params={"limit": 5},
    )

    assert response.status_code == 200

    payload = response.json()

    assert payload["total"] == 12
    assert len(payload["items"]) == 5
    assert payload["has_more"] is True


def test_failed_health_check_filter(
    operational_client: tuple[TestClient, int, int, str],
) -> None:
    client, _, service_id, _ = operational_client

    response = client.get(
        f"/api/v1/operations/services/{service_id}/checks",
        params={"success": "false"},
    )

    assert response.status_code == 200

    payload = response.json()

    assert payload["total"] == 4

    assert all(not item["success"] for item in payload["items"])


def test_health_check_type_filter(
    operational_client: tuple[TestClient, int, int, str],
) -> None:
    client, _, service_id, _ = operational_client

    response = client.get(
        f"/api/v1/operations/services/{service_id}/checks",
        params={"check_type": "tcp"},
    )

    assert response.status_code == 200
    assert response.json()["total"] == 1


def test_unknown_host() -> None:
    with TestClient(app) as client:
        response = client.get("/api/v1/operations/hosts/999999/trends")

    assert response.status_code == 404


def test_unknown_service() -> None:
    with TestClient(app) as client:
        response = client.get("/api/v1/operations/services/999999/checks")

    assert response.status_code == 404


@pytest.mark.parametrize(
    "path",
    [
        "/api/v1/operations/availability?hours=0",
        "/api/v1/operations/availability?hours=169",
        "/api/v1/operations/timeline?limit=0",
        "/api/v1/operations/timeline?limit=501",
        "/api/v1/operations/timeline?offset=-1",
        "/api/v1/operations/hosts/1/trends?limit=2001",
    ],
)
def test_invalid_query_parameters(path: str) -> None:
    with TestClient(app) as client:
        response = client.get(path)

    assert response.status_code == 422
    assert "X-Request-ID" in response.headers
