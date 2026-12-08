import socket
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_db
from app.models import Host, Service
from app.monitoring.service import ServiceMonitor
from app.schemas.services import (
    HealthCheckRecord,
    ServiceLogs,
    ServiceRecord,
    ServiceSnapshot,
)
from app.services.service_monitor import get_service_history

router = APIRouter(
    prefix="/api/v1/services",
    tags=["Infrastructure Services"],
)

DatabaseSession = Annotated[Session, Depends(get_db)]


def find_service(
    db: Session,
    service_id: int,
) -> Service:
    service = db.get(Service, service_id)

    if service is None:
        raise HTTPException(
            status_code=404,
            detail="Service not found",
        )

    return service


def require_local_service(
    db: Session,
    service: Service,
) -> None:
    host = db.get(Host, service.host_id)

    if (
        host is None
        or host.hostname != socket.gethostname()
        or not host.enabled
        or not service.enabled
    ):
        raise HTTPException(
            status_code=409,
            detail="Service is not enabled on the local host",
        )


@router.get("", response_model=list[ServiceRecord])
def list_services(
    db: DatabaseSession,
) -> list[ServiceRecord]:
    services = db.scalars(select(Service).order_by(Service.id)).all()

    return [ServiceRecord.model_validate(service) for service in services]


@router.get(
    "/{service_id}",
    response_model=ServiceRecord,
)
def get_service(
    service_id: int,
    db: DatabaseSession,
) -> ServiceRecord:
    service = find_service(db, service_id)

    return ServiceRecord.model_validate(service)


@router.get(
    "/{service_id}/live",
    response_model=ServiceSnapshot,
)
def live_service_status(
    service_id: int,
    db: DatabaseSession,
) -> ServiceSnapshot:
    service = find_service(db, service_id)

    require_local_service(db, service)

    monitor = ServiceMonitor(
        timeout=get_settings().check_timeout_seconds,
    )

    return monitor.inspect(service.unit_name)


@router.get(
    "/{service_id}/history",
    response_model=list[HealthCheckRecord],
)
def service_history(
    service_id: int,
    db: DatabaseSession,
    limit: Annotated[int, Query(ge=1, le=1000)] = 100,
) -> list[HealthCheckRecord]:
    find_service(db, service_id)

    checks = get_service_history(
        db,
        service_id,
        limit,
    )

    return [HealthCheckRecord.model_validate(check) for check in checks]


@router.get(
    "/{service_id}/logs",
    response_model=ServiceLogs,
)
def service_logs(
    service_id: int,
    db: DatabaseSession,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> ServiceLogs:
    service = find_service(db, service_id)

    require_local_service(db, service)

    monitor = ServiceMonitor(
        timeout=get_settings().check_timeout_seconds,
    )

    return monitor.read_logs(
        service.unit_name,
        limit,
    )
