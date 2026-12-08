from collections.abc import Generator
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.main import app
from app.models import AuditLog, Host, Incident, Service
from app.services.incident_service import (
    IncidentStateError,
    acknowledge_incident,
    evaluate_incident,
    get_incident_statistics,
)

pytestmark = pytest.mark.integration

client = TestClient(app)


@pytest.fixture
def isolated_service() -> Generator[
    tuple[Session, Service],
    None,
    None,
]:
    with SessionLocal() as session:
        try:
            host = Host(
                hostname=f"test-{uuid4().hex}",
                address="127.0.0.1",
                operating_system="Linux",
                enabled=True,
            )

            session.add(host)
            session.flush()

            service = Service(
                host_id=host.id,
                name="Test Service",
                unit_name="test.service",
                check_type="tcp",
                target="127.0.0.1",
                port=12345,
                enabled=True,
                auto_recover=False,
            )

            session.add(service)
            session.flush()

            yield session, service

        finally:
            session.rollback()


def observe(
    session: Session,
    service: Service,
    status: str,
    timestamp: datetime,
) -> Incident | None:
    return evaluate_incident(
        session=session,
        service=service,
        overall_status=status,
        message=f"Test observation: {status}",
        checked_at=timestamp,
        failure_threshold=2,
        resolution_threshold=2,
    )


def test_single_failure_does_not_open_incident(
    isolated_service: tuple[Session, Service],
) -> None:
    session, service = isolated_service

    incident = observe(
        session,
        service,
        "inactive",
        datetime.now(UTC),
    )

    assert incident is None


def test_consecutive_failures_open_incident(
    isolated_service: tuple[Session, Service],
) -> None:
    session, service = isolated_service
    now = datetime.now(UTC)

    observe(
        session,
        service,
        "inactive",
        now,
    )

    incident = observe(
        session,
        service,
        "inactive",
        now + timedelta(seconds=15),
    )

    assert incident is not None
    assert incident.status == "open"
    assert incident.failure_count == 2
    assert incident.severity == "high"


def test_duplicate_incident_prevention(
    isolated_service: tuple[Session, Service],
) -> None:
    session, service = isolated_service
    now = datetime.now(UTC)

    for offset in range(5):
        observe(
            session,
            service,
            "inactive",
            now + timedelta(seconds=offset),
        )

    count = session.scalar(
        select(func.count()).select_from(Incident).where(Incident.service_id == service.id)
    )

    assert count == 1


def test_automatic_incident_resolution(
    isolated_service: tuple[Session, Service],
) -> None:
    session, service = isolated_service
    now = datetime.now(UTC)

    observe(session, service, "inactive", now)

    incident = observe(
        session,
        service,
        "inactive",
        now + timedelta(seconds=15),
    )

    assert incident is not None

    observe(
        session,
        service,
        "healthy",
        now + timedelta(seconds=30),
    )

    assert incident.status == "open"

    observe(
        session,
        service,
        "healthy",
        now + timedelta(seconds=45),
    )

    assert incident.status == "resolved"
    assert incident.resolved_at is not None


def test_acknowledge_incident(
    isolated_service: tuple[Session, Service],
) -> None:
    session, service = isolated_service
    now = datetime.now(UTC)

    observe(session, service, "inactive", now)

    incident = observe(
        session,
        service,
        "inactive",
        now + timedelta(seconds=15),
    )

    assert incident is not None

    result = acknowledge_incident(
        session,
        incident.id,
        "test-operator",
    )

    assert result.status == "acknowledged"
    assert result.acknowledged_at is not None

    with pytest.raises(IncidentStateError):
        acknowledge_incident(
            session,
            incident.id,
            "test-operator",
        )


def test_incident_audit_creation(
    isolated_service: tuple[Session, Service],
) -> None:
    session, service = isolated_service
    now = datetime.now(UTC)

    observe(session, service, "inactive", now)

    incident = observe(
        session,
        service,
        "inactive",
        now + timedelta(seconds=15),
    )

    assert incident is not None

    session.flush()

    event = session.scalar(
        select(AuditLog).where(
            AuditLog.resource_type == "incident",
            AuditLog.resource_id == str(incident.id),
            AuditLog.action == "incident.created",
        )
    )

    assert event is not None
    assert event.details["detection_delay_seconds"] == 15.0


def test_severity_escalation(
    isolated_service: tuple[Session, Service],
) -> None:
    session, service = isolated_service
    now = datetime.now(UTC)

    observe(session, service, "degraded", now)

    incident = observe(
        session,
        service,
        "degraded",
        now + timedelta(seconds=15),
    )

    assert incident is not None
    assert incident.severity == "medium"

    observe(
        session,
        service,
        "failed",
        now + timedelta(seconds=30),
    )

    assert incident.severity == "high"


def test_incident_statistics(
    isolated_service: tuple[Session, Service],
) -> None:
    session, service = isolated_service
    now = datetime.now(UTC)

    before = get_incident_statistics(session)

    observe(session, service, "inactive", now)

    observe(
        session,
        service,
        "inactive",
        now + timedelta(seconds=15),
    )

    session.flush()

    after = get_incident_statistics(session)

    assert after.total_incidents == before.total_incidents + 1

    assert after.active_incidents == before.active_incidents + 1


def test_incident_list_endpoint() -> None:
    response = client.get("/api/v1/incidents")

    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_incident_statistics_endpoint() -> None:
    response = client.get("/api/v1/incidents/statistics")

    assert response.status_code == 200
    assert "mttr_seconds" in response.json()


def test_unknown_incident_endpoint() -> None:
    response = client.get("/api/v1/incidents/999999")

    assert response.status_code == 404


def test_unknown_acknowledgement_endpoint() -> None:
    response = client.post(
        "/api/v1/incidents/999999/acknowledge",
        json={"actor": "test-operator"},
    )

    assert response.status_code == 404


def test_invalid_incident_filter() -> None:
    response = client.get("/api/v1/incidents?status=invalid")

    assert response.status_code == 422
