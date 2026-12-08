from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes.services import (
    find_service,
    require_local_service,
)
from app.core.config import get_settings
from app.db.session import get_db
from app.models import HealthCheck
from app.monitoring.network import NetworkMonitor
from app.monitoring.service import ServiceMonitor
from app.schemas.network import (
    CombinedServiceHealth,
    NetworkCheckResult,
)
from app.schemas.services import HealthCheckRecord
from app.services.network_service import (
    inspect_service_health,
    run_network_check,
)

router = APIRouter(
    prefix="/api/v1/network",
    tags=["Network Monitoring"],
)

DatabaseSession = Annotated[Session, Depends(get_db)]


@router.get(
    "/{service_id}/live",
    response_model=NetworkCheckResult,
)
def live_network_check(
    service_id: int,
    db: DatabaseSession,
) -> NetworkCheckResult:
    service = find_service(db, service_id)
    require_local_service(db, service)

    monitor = NetworkMonitor(get_settings().check_timeout_seconds)

    result = run_network_check(service, monitor)

    if result is None:
        raise HTTPException(
            status_code=422,
            detail="Network check is not configured",
        )

    return result


@router.get(
    "/{service_id}/health",
    response_model=CombinedServiceHealth,
)
def combined_health(
    service_id: int,
    db: DatabaseSession,
) -> CombinedServiceHealth:
    service = find_service(db, service_id)
    require_local_service(db, service)

    timeout = get_settings().check_timeout_seconds

    return inspect_service_health(
        service,
        ServiceMonitor(timeout),
        NetworkMonitor(timeout),
    )


@router.get(
    "/{service_id}/history",
    response_model=list[HealthCheckRecord],
)
def network_history(
    service_id: int,
    db: DatabaseSession,
    limit: Annotated[int, Query(ge=1, le=1000)] = 100,
) -> list[HealthCheckRecord]:
    find_service(db, service_id)

    statement = (
        select(HealthCheck)
        .where(
            HealthCheck.service_id == service_id,
            HealthCheck.check_type.in_(["http", "tcp", "dns"]),
        )
        .order_by(
            HealthCheck.checked_at.desc(),
            HealthCheck.id.desc(),
        )
        .limit(limit)
    )

    return [HealthCheckRecord.model_validate(check) for check in db.scalars(statement)]
