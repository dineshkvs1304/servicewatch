from collections.abc import Generator
from datetime import UTC, datetime, timedelta
from unittest.mock import patch
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.main import app
from app.models import (
    AuditLog,
    Host,
    Incident,
    RecoveryAttempt,
    Service,
)
from app.recovery.executor import ExecutionResult
from app.services.recovery_service import (
    finish_recovery,
    recover_incident,
    reserve_recovery,
)

pytestmark = pytest.mark.integration

client = TestClient(app)


@pytest.fixture
def recovery_incident() -> Generator[int, None, None]:
    hostname = f"recovery-test-{uuid4().hex}"

    with SessionLocal.begin() as session:
        host = Host(
            hostname=hostname,
            address="127.0.0.1",
            operating_system="Linux",
            enabled=True,
        )

        session.add(host)
        session.flush()

        service = Service(
            host_id=host.id,
            name="Recovery Test",
            unit_name="nginx.service",
            check_type="http",
            target="http://127.0.0.1",
            port=80,
            enabled=True,
            auto_recover=True,
            status="inactive",
        )

        session.add(service)
        session.flush()

        incident = Incident(
            service_id=service.id,
            title="Recovery test incident",
            description="Isolated integration test",
            severity="high",
            status="open",
            failure_count=2,
            detected_at=datetime.now(UTC),
        )

        session.add(incident)
        session.flush()

        incident_id = incident.id
        service_id = service.id
        host_id = host.id

    settings = get_settings().model_copy(
        update={
            "recovery_enabled": True,
            "recovery_max_attempts": 3,
            "recovery_cooldown_seconds": 60,
        }
    )

    try:
        with (
            patch(
                "app.services.recovery_service.get_settings",
                return_value=settings,
            ),
            patch(
                "app.services.recovery_service.socket.gethostname",
                return_value=hostname,
            ),
        ):
            yield incident_id

    finally:
        with SessionLocal.begin() as session:
            session.execute(
                delete(AuditLog).where(
                    AuditLog.resource_type == "incident",
                    AuditLog.resource_id == str(incident_id),
                )
            )

            session.execute(
                delete(RecoveryAttempt).where(RecoveryAttempt.incident_id == incident_id)
            )

            session.execute(delete(Incident).where(Incident.id == incident_id))

            session.execute(delete(Service).where(Service.id == service_id))

            session.execute(delete(Host).where(Host.id == host_id))


def test_recovery_reservation(
    recovery_incident: int,
) -> None:
    reservation = reserve_recovery(recovery_incident)

    assert reservation is not None

    with SessionLocal() as session:
        attempt = session.get(
            RecoveryAttempt,
            reservation.attempt_id,
        )

        incident = session.get(
            Incident,
            recovery_incident,
        )

        assert attempt is not None
        assert attempt.status == "running"
        assert attempt.attempt_number == 1

        assert incident is not None
        assert incident.status == "recovering"


def test_duplicate_recovery_prevention(
    recovery_incident: int,
) -> None:
    assert reserve_recovery(recovery_incident) is not None

    assert reserve_recovery(recovery_incident) is None


def test_successful_recovery(
    recovery_incident: int,
) -> None:
    with (
        patch(
            "app.services.recovery_service.RecoveryExecutor.restart_service",
            return_value=ExecutionResult(
                True,
                0,
                "Restart completed",
                "",
            ),
        ),
        patch(
            "app.services.recovery_service.verify_service",
            return_value=(True, "Verified"),
        ),
    ):
        assert recover_incident(recovery_incident)

    with SessionLocal() as session:
        attempt = session.scalar(
            select(RecoveryAttempt).where(RecoveryAttempt.incident_id == recovery_incident)
        )

        assert attempt is not None
        assert attempt.status == "successful"
        assert attempt.finished_at is not None


def test_failed_recovery(
    recovery_incident: int,
) -> None:
    with patch(
        "app.services.recovery_service.RecoveryExecutor.restart_service",
        return_value=ExecutionResult(
            False,
            1,
            "",
            "Permission denied",
        ),
    ):
        assert not recover_incident(recovery_incident)

    with SessionLocal() as session:
        attempt = session.scalar(
            select(RecoveryAttempt).where(RecoveryAttempt.incident_id == recovery_incident)
        )

        assert attempt is not None
        assert attempt.status == "failed"
        assert attempt.error == "Permission denied"


def test_failed_post_restart_verification(
    recovery_incident: int,
) -> None:
    with (
        patch(
            "app.services.recovery_service.RecoveryExecutor.restart_service",
            return_value=ExecutionResult(
                True,
                0,
                "",
                "",
            ),
        ),
        patch(
            "app.services.recovery_service.verify_service",
            return_value=(False, "Service remains unhealthy"),
        ),
    ):
        assert not recover_incident(recovery_incident)


def test_cooldown_prevents_immediate_retry(
    recovery_incident: int,
) -> None:
    reservation = reserve_recovery(recovery_incident)

    assert reservation is not None

    finish_recovery(
        reservation,
        ExecutionResult(False, 1, "", "Failed"),
        False,
        "Verification skipped",
    )

    assert reserve_recovery(recovery_incident) is None


def test_attempt_limit(
    recovery_incident: int,
) -> None:
    for _ in range(3):
        reservation = reserve_recovery(recovery_incident)

        assert reservation is not None

        finish_recovery(
            reservation,
            ExecutionResult(False, 1, "", "Failed"),
            False,
            "Verification skipped",
        )

        with SessionLocal.begin() as session:
            attempt = session.get(
                RecoveryAttempt,
                reservation.attempt_id,
            )

            assert attempt is not None

            attempt.finished_at = datetime.now(UTC) - timedelta(seconds=61)

    assert reserve_recovery(recovery_incident) is None


def test_recovery_audit_event(
    recovery_incident: int,
) -> None:
    reservation = reserve_recovery(recovery_incident)

    assert reservation is not None

    with SessionLocal() as session:
        event = session.scalar(
            select(AuditLog).where(
                AuditLog.resource_type == "incident",
                AuditLog.resource_id == str(recovery_incident),
                AuditLog.action == "recovery.started",
            )
        )

        assert event is not None
        assert event.actor == "recovery-worker"


def test_recovery_attempts_endpoint() -> None:
    response = client.get("/api/v1/recovery/attempts")

    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_recovery_statistics_endpoint() -> None:
    response = client.get("/api/v1/recovery/statistics")

    assert response.status_code == 200
    assert "success_rate_percent" in response.json()


def test_unknown_recovery_attempt() -> None:
    response = client.get("/api/v1/recovery/attempts/999999")

    assert response.status_code == 404


def test_unknown_recovery_incident() -> None:
    response = client.get("/api/v1/recovery/incidents/999999/attempts")

    assert response.status_code == 404


def test_unknown_recovery_policy() -> None:
    response = client.get("/api/v1/recovery/policies/999999")

    assert response.status_code == 404
