from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import Host, Service
from app.schemas.operations import (
    AvailabilityReport,
    HealthHistoryPage,
    HostInventoryItem,
    InfrastructureOverview,
    MetricTrend,
    TimelinePage,
)
from app.services.operations_service import (
    get_availability_report,
    get_health_history,
    get_host_inventory,
    get_infrastructure_overview,
    get_metric_trend,
    get_timeline,
)

router = APIRouter(
    prefix="/api/v1/operations",
    tags=["Infrastructure Operations"],
)

DatabaseSession = Annotated[
    Session,
    Depends(get_db),
]

WindowHours = Annotated[
    int,
    Query(ge=1, le=168),
]

PageLimit = Annotated[
    int,
    Query(ge=1, le=500),
]

PageOffset = Annotated[
    int,
    Query(ge=0, le=100000),
]


@router.get(
    "/overview",
    response_model=InfrastructureOverview,
    summary="Get infrastructure overview",
)
def infrastructure_overview(
    db: DatabaseSession,
) -> InfrastructureOverview:
    return get_infrastructure_overview(db)


@router.get(
    "/hosts",
    response_model=list[HostInventoryItem],
    summary="List registered infrastructure hosts",
)
def host_inventory(
    db: DatabaseSession,
) -> list[HostInventoryItem]:
    return get_host_inventory(db)


@router.get(
    "/availability",
    response_model=AvailabilityReport,
    summary="Get sampled service availability",
)
def availability_report(
    db: DatabaseSession,
    hours: WindowHours = 24,
) -> AvailabilityReport:
    return get_availability_report(
        db,
        hours=hours,
    )


@router.get(
    "/hosts/{host_id}/trends",
    response_model=MetricTrend,
    summary="Get historical host metric trends",
)
def metric_trends(
    host_id: int,
    db: DatabaseSession,
    hours: WindowHours = 24,
    limit: Annotated[
        int,
        Query(ge=1, le=2000),
    ] = 300,
) -> MetricTrend:
    if db.get(Host, host_id) is None:
        raise HTTPException(
            status_code=404,
            detail="Host not found",
        )

    return get_metric_trend(
        session=db,
        host_id=host_id,
        hours=hours,
        limit=limit,
    )


@router.get(
    "/timeline",
    response_model=TimelinePage,
    summary="Get operational audit timeline",
)
def operational_timeline(
    db: DatabaseSession,
    limit: PageLimit = 50,
    offset: PageOffset = 0,
    resource_type: Annotated[
        str | None,
        Query(max_length=100),
    ] = None,
    outcome: Annotated[
        str | None,
        Query(max_length=30),
    ] = None,
) -> TimelinePage:
    return get_timeline(
        session=db,
        limit=limit,
        offset=offset,
        resource_type=resource_type,
        outcome=outcome,
    )


@router.get(
    "/services/{service_id}/checks",
    response_model=HealthHistoryPage,
    summary="Get paginated service health checks",
)
def service_health_history(
    service_id: int,
    db: DatabaseSession,
    limit: PageLimit = 50,
    offset: PageOffset = 0,
    success: bool | None = None,
    check_type: Annotated[
        str | None,
        Query(max_length=30),
    ] = None,
) -> HealthHistoryPage:
    if db.get(Service, service_id) is None:
        raise HTTPException(
            status_code=404,
            detail="Service not found",
        )

    return get_health_history(
        session=db,
        service_id=service_id,
        limit=limit,
        offset=offset,
        success=success,
        check_type=check_type,
    )
