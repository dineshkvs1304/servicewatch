import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.db.session import SessionLocal
from app.main import app
from app.models import Service
from app.monitoring.service import ServiceMonitor
from app.services.service_monitor import (
    get_registered_services,
    get_service_history,
    persist_service_check,
)

pytestmark = pytest.mark.integration

client = TestClient(app)


def test_registered_services() -> None:
    with SessionLocal() as session:
        services = get_registered_services(session)

        names = {service.name for service in services}

        assert {"Nginx", "PostgreSQL", "SSH"}.issubset(names)


def test_service_check_persistence() -> None:
    with SessionLocal() as session:
        try:
            service = session.scalar(select(Service).where(Service.name == "Nginx"))

            assert service is not None

            snapshot = ServiceMonitor().inspect(service.unit_name)

            check = persist_service_check(
                session,
                service,
                snapshot,
            )

            assert check.id is not None
            assert check.service_id == service.id
            assert check.check_type == "systemd"
            assert service.status == snapshot.status
            assert check.success == (snapshot.status == "healthy")
        finally:
            session.rollback()


def test_service_history_query() -> None:
    with SessionLocal() as session:
        try:
            service = session.scalar(select(Service).where(Service.name == "Nginx"))

            assert service is not None

            snapshot = ServiceMonitor().inspect(service.unit_name)

            persist_service_check(
                session,
                service,
                snapshot,
            )

            history = get_service_history(
                session,
                service.id,
                limit=1,
            )

            assert len(history) == 1
            assert history[0].service_id == service.id
        finally:
            session.rollback()


def test_list_services_endpoint() -> None:
    response = client.get("/api/v1/services")

    assert response.status_code == 200
    assert len(response.json()) >= 3


def test_unknown_service_endpoint() -> None:
    response = client.get("/api/v1/services/999999")

    assert response.status_code == 404


def test_live_service_endpoint() -> None:
    services = client.get("/api/v1/services").json()

    nginx = next(service for service in services if service["name"] == "Nginx")

    response = client.get(f"/api/v1/services/{nginx['id']}/live")

    assert response.status_code == 200
    assert response.json()["unit_name"] == "nginx.service"


def test_invalid_service_history_limit() -> None:
    response = client.get("/api/v1/services/1/history?limit=0")

    assert response.status_code == 422


def test_invalid_service_log_limit() -> None:
    response = client.get("/api/v1/services/1/logs?limit=101")

    assert response.status_code == 422
