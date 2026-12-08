import socket

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import HealthCheck, Host, Service
from app.monitoring.service import ServiceMonitor
from app.schemas.services import ServiceSnapshot


def get_registered_services(
    session: Session,
) -> list[Service]:
    statement = (
        select(Service)
        .join(Host, Service.host_id == Host.id)
        .where(
            Host.hostname == socket.gethostname(),
            Host.enabled.is_(True),
            Service.enabled.is_(True),
        )
        .order_by(Service.id)
    )

    return list(session.scalars(statement).all())


def persist_service_check(
    session: Session,
    service: Service,
    snapshot: ServiceSnapshot,
) -> HealthCheck:
    service.status = snapshot.status

    check = HealthCheck(
        service_id=service.id,
        check_type="systemd",
        success=snapshot.status == "healthy",
        latency_ms=snapshot.latency_ms,
        message=snapshot.message,
        checked_at=snapshot.checked_at,
    )

    session.add(check)
    session.flush()

    return check


def check_registered_services(
    session: Session,
    monitor: ServiceMonitor | None = None,
) -> list[ServiceSnapshot]:
    monitor = monitor or ServiceMonitor()

    snapshots: list[ServiceSnapshot] = []

    for service in get_registered_services(session):
        snapshot = monitor.inspect(service.unit_name)

        persist_service_check(
            session,
            service,
            snapshot,
        )

        snapshots.append(snapshot)

    return snapshots


def get_service_history(
    session: Session,
    service_id: int,
    limit: int = 100,
) -> list[HealthCheck]:
    statement = (
        select(HealthCheck)
        .where(HealthCheck.service_id == service_id)
        .order_by(
            HealthCheck.checked_at.desc(),
            HealthCheck.id.desc(),
        )
        .limit(limit)
    )

    return list(session.scalars(statement).all())
