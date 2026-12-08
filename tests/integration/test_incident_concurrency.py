from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import pytest
from sqlalchemy import delete, select

from app.db.session import SessionLocal
from app.models import AuditLog, Host, Incident, Service
from app.services.incident_service import (
    IncidentStateError,
    acknowledge_incident,
)

pytestmark = pytest.mark.integration


@pytest.fixture
def concurrent_incident() -> Iterator[int]:
    identifier = uuid4().hex

    with SessionLocal.begin() as session:
        host = Host(
            hostname=f"concurrency-test-{identifier}",
            address="127.0.0.1",
            operating_system="Linux",
            enabled=False,
        )

        session.add(host)
        session.flush()

        service = Service(
            host_id=host.id,
            name="Concurrency Test Service",
            unit_name="concurrency-test.service",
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
            title="Concurrent acknowledgement test",
            description="Temporary transaction isolation test",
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


@pytest.mark.parametrize("worker_count", [2, 4, 8])
def test_concurrent_acknowledgement(
    concurrent_incident: int,
    worker_count: int,
) -> None:
    barrier = Barrier(worker_count)

    def attempt(worker_id: int) -> str:
        barrier.wait(timeout=15)

        try:
            with SessionLocal.begin() as session:
                acknowledge_incident(
                    session,
                    concurrent_incident,
                    f"operator-{worker_id}",
                )

            return "acknowledged"

        except IncidentStateError:
            return "conflict"

    with ThreadPoolExecutor(max_workers=worker_count) as executor:
        results = list(
            executor.map(
                attempt,
                range(worker_count),
            )
        )

    assert results.count("acknowledged") == 1
    assert results.count("conflict") == worker_count - 1

    with SessionLocal() as session:
        incident = session.get(
            Incident,
            concurrent_incident,
        )

        assert incident is not None
        assert incident.status == "acknowledged"
        assert incident.acknowledged_at is not None

        events = list(
            session.scalars(
                select(AuditLog).where(
                    AuditLog.resource_type == "incident",
                    AuditLog.resource_id == str(concurrent_incident),
                    AuditLog.action == "incident.acknowledged",
                )
            )
        )

        assert len(events) == 1
        assert events[0].actor.startswith("operator-")
