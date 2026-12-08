from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import Host
from app.monitoring.system import SystemMonitor
from app.schemas.metrics import MetricRecord, SystemSnapshot
from app.services.metrics_service import (
    get_latest_metric,
    get_metric_history,
)

router = APIRouter(
    prefix="/api/v1/metrics",
    tags=["System Metrics"],
)

DatabaseSession = Annotated[Session, Depends(get_db)]


@router.get("/live", response_model=SystemSnapshot)
def live_metrics() -> SystemSnapshot:
    return SystemMonitor().collect()


@router.get("/{host_id}/latest", response_model=MetricRecord)
def latest_metric(
    host_id: int,
    db: DatabaseSession,
) -> MetricRecord:
    if db.get(Host, host_id) is None:
        raise HTTPException(
            status_code=404,
            detail="Host not found",
        )

    metric = get_latest_metric(db, host_id)

    if metric is None:
        raise HTTPException(
            status_code=404,
            detail="No metrics available for this host",
        )

    return MetricRecord.model_validate(metric)


@router.get(
    "/{host_id}/history",
    response_model=list[MetricRecord],
)
def metric_history(
    host_id: int,
    db: DatabaseSession,
    limit: Annotated[int, Query(ge=1, le=1000)] = 100,
) -> list[MetricRecord]:
    if db.get(Host, host_id) is None:
        raise HTTPException(
            status_code=404,
            detail="Host not found",
        )

    metrics = get_metric_history(
        session=db,
        host_id=host_id,
        limit=limit,
    )

    return [MetricRecord.model_validate(metric) for metric in metrics]
