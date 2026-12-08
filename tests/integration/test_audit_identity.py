from collections.abc import Iterator
from unittest.mock import patch
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import delete, select

from app.core.security import hash_password
from app.core.security_config import SecuritySettings
from app.db.session import SessionLocal
from app.main import app
from app.models import AuditLog, Host, Incident, Service

pytestmark = pytest.mark.integration

client = TestClient(app)

OPERATOR_PASSWORD = "test-audit-operator-password"
VIEWER_PASSWORD = "test-audit-viewer-password"


@pytest.fixture(scope="module")
def audit_security_settings() -> SecuritySettings:
    return SecuritySettings(
        enabled=True,
        operator_username="audit-operator",
        operator_password_hash=SecretStr(hash_password(OPERATOR_PASSWORD)),
        viewer_username="audit-viewer",
        viewer_password_hash=SecretStr(hash_password(VIEWER_PASSWORD)),
    )


@pytest.fixture(autouse=True)
def enforce_audit_authentication(
    isolated_test_security: None,
    audit_security_settings: SecuritySettings,
) -> Iterator[None]:
    with patch(
        "app.core.security_middleware.get_security_settings",
        return_value=audit_security_settings,
    ):
        yield


@pytest.fixture
def isolated_incident() -> Iterator[int]:
    identifier = uuid4().hex

    with SessionLocal.begin() as session:
        host = Host(
            hostname=f"audit-test-{identifier}",
            address="127.0.0.1",
            operating_system="Linux",
            enabled=False,
        )

        session.add(host)
        session.flush()

        service = Service(
            host_id=host.id,
            name="Audit Test Service",
            unit_name="audit-test.service",
            check_type="tcp",
            target="127.0.0.1",
            port=9999,
            enabled=False,
            auto_recover=False,
            status="failed",
        )

        session.add(service)
        session.flush()

        incident = Incident(
            service_id=service.id,
            title="Audit identity test",
            description="Isolated security integration test",
            severity="high",
            status="open",
            failure_count=2,
        )

        session.add(incident)
        session.flush()

        host_id = host.id
        service_id = service.id
        incident_id = incident.id

    try:
        yield incident_id

    finally:
        with SessionLocal.begin() as session:
            session.execute(
                delete(AuditLog).where(
                    AuditLog.resource_type == "incident",
                    AuditLog.resource_id == str(incident_id),
                )
            )

            session.execute(delete(Incident).where(Incident.id == incident_id))

            session.execute(delete(Service).where(Service.id == service_id))

            session.execute(delete(Host).where(Host.id == host_id))


def test_forged_actor_is_ignored(
    isolated_incident: int,
) -> None:
    response = client.post(
        f"/api/v1/incidents/{isolated_incident}/acknowledge",
        auth=("audit-operator", OPERATOR_PASSWORD),
        json={"actor": "forged-administrator"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "acknowledged"

    with SessionLocal() as session:
        event = session.scalar(
            select(AuditLog).where(
                AuditLog.resource_type == "incident",
                AuditLog.resource_id == str(isolated_incident),
                AuditLog.action == "incident.acknowledged",
            )
        )

        assert event is not None
        assert event.actor == "audit-operator"
        assert event.actor != "forged-administrator"


def test_default_actor_is_not_used(
    isolated_incident: int,
) -> None:
    response = client.post(
        f"/api/v1/incidents/{isolated_incident}/acknowledge",
        auth=("audit-operator", OPERATOR_PASSWORD),
        json={},
    )

    assert response.status_code == 200

    audit = client.get(
        f"/api/v1/incidents/{isolated_incident}/audit",
        auth=("audit-operator", OPERATOR_PASSWORD),
    )

    assert audit.status_code == 200

    events = [event for event in audit.json() if event["action"] == "incident.acknowledged"]

    assert len(events) == 1
    assert events[0]["actor"] == "audit-operator"


def test_viewer_cannot_impersonate_operator(
    isolated_incident: int,
) -> None:
    response = client.post(
        f"/api/v1/incidents/{isolated_incident}/acknowledge",
        auth=("audit-viewer", VIEWER_PASSWORD),
        json={"actor": "audit-operator"},
    )

    assert response.status_code == 403

    with SessionLocal() as session:
        incident = session.get(
            Incident,
            isolated_incident,
        )

        assert incident is not None
        assert incident.status == "open"


def test_unauthenticated_acknowledgement_rejected(
    isolated_incident: int,
) -> None:
    response = client.post(
        f"/api/v1/incidents/{isolated_incident}/acknowledge",
        json={"actor": "audit-operator"},
    )

    assert response.status_code == 401

    with SessionLocal() as session:
        incident = session.get(
            Incident,
            isolated_incident,
        )

        assert incident is not None
        assert incident.status == "open"


def test_duplicate_acknowledgement_rejected(
    isolated_incident: int,
) -> None:
    path = f"/api/v1/incidents/{isolated_incident}/acknowledge"

    first = client.post(
        path,
        auth=("audit-operator", OPERATOR_PASSWORD),
        json={},
    )

    second = client.post(
        path,
        auth=("audit-operator", OPERATOR_PASSWORD),
        json={"actor": "another-operator"},
    )

    assert first.status_code == 200
    assert second.status_code == 409

    with SessionLocal() as session:
        events = list(
            session.scalars(
                select(AuditLog).where(
                    AuditLog.resource_type == "incident",
                    AuditLog.resource_id == str(isolated_incident),
                    AuditLog.action == "incident.acknowledged",
                )
            )
        )

        assert len(events) == 1
        assert events[0].actor == "audit-operator"
