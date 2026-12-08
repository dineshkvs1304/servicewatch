import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.db.session import SessionLocal
from app.main import app
from app.models import HealthCheck, Service
from app.monitoring.network import NetworkMonitor
from app.monitoring.service import ServiceMonitor
from app.services.network_service import (
    check_combined_services,
    persist_network_check,
)

pytestmark = pytest.mark.integration

client = TestClient(app)


def test_real_nginx_http_check() -> None:
    result = NetworkMonitor().check_http("http://127.0.0.1")

    assert result.success
    assert result.status_code == 200


def test_real_postgresql_tcp_check() -> None:
    result = NetworkMonitor().check_tcp("127.0.0.1", 5432)

    assert result.success


def test_real_ssh_tcp_check() -> None:
    result = NetworkMonitor().check_tcp("127.0.0.1", 22)

    assert result.success


def test_network_check_persistence() -> None:
    with SessionLocal() as session:
        try:
            service = session.scalar(select(Service).where(Service.name == "Nginx"))

            assert service is not None

            result = NetworkMonitor().check_http("http://127.0.0.1")

            check = persist_network_check(
                session,
                service,
                result,
            )

            stored = session.get(
                HealthCheck,
                check.id,
            )

            assert stored is not None
            assert stored.check_type == "http"
            assert stored.success
        finally:
            session.rollback()


def test_combined_service_collection() -> None:
    with SessionLocal() as session:
        try:
            results = check_combined_services(
                session,
                ServiceMonitor(),
                NetworkMonitor(),
            )

            assert len(results) >= 3

            expected = {
                "Nginx",
                "PostgreSQL",
                "SSH",
            }

            healthy = {
                result.service_name for result in results if result.overall_status == "healthy"
            }

            assert expected.issubset(healthy)
        finally:
            session.rollback()


def test_network_live_endpoint() -> None:
    response = client.get("/api/v1/network/1/live")

    assert response.status_code == 200
    assert response.json()["check_type"] == "http"


def test_combined_health_endpoint() -> None:
    response = client.get("/api/v1/network/1/health")

    assert response.status_code == 200
    assert response.json()["overall_status"] == "healthy"


def test_network_history_endpoint() -> None:
    response = client.get("/api/v1/network/1/history?limit=5")

    assert response.status_code == 200

    records = response.json()

    assert len(records) <= 5

    assert all(record["check_type"] in {"http", "tcp", "dns"} for record in records)


def test_unknown_network_service() -> None:
    response = client.get("/api/v1/network/999999/live")

    assert response.status_code == 404


def test_invalid_network_history_limit() -> None:
    response = client.get("/api/v1/network/1/history?limit=0")

    assert response.status_code == 422
