from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_db
from app.models import Incident, RecoveryAttempt, Service
from app.recovery.policy import ALLOWED_RECOVERY_UNITS
from app.schemas.recovery import (
    RecoveryAttemptRecord,
    RecoveryPolicyRecord,
    RecoveryStatistics,
)
from app.services.recovery_service import get_recovery_statistics

router = APIRouter(
    prefix="/api/v1/recovery",
    tags=["Automated Recovery"],
)

DatabaseSession = Annotated[Session, Depends(get_db)]


@router.get(
    "/attempts",
    response_model=list[RecoveryAttemptRecord],
)
def list_attempts(
    db: DatabaseSession,
    incident_id: int | None = None,
    limit: Annotated[int, Query(ge=1, le=1000)] = 100,
) -> list[RecoveryAttemptRecord]:
    statement = select(RecoveryAttempt)

    if incident_id is not None:
        statement = statement.where(RecoveryAttempt.incident_id == incident_id)

    statement = statement.order_by(
        RecoveryAttempt.started_at.desc(),
        RecoveryAttempt.id.desc(),
    ).limit(limit)

    return [RecoveryAttemptRecord.model_validate(attempt) for attempt in db.scalars(statement)]


@router.get(
    "/statistics",
    response_model=RecoveryStatistics,
)
def recovery_statistics() -> RecoveryStatistics:
    return get_recovery_statistics()


@router.get(
    "/attempts/{attempt_id}",
    response_model=RecoveryAttemptRecord,
)
def attempt_details(
    attempt_id: int,
    db: DatabaseSession,
) -> RecoveryAttemptRecord:
    attempt = db.get(RecoveryAttempt, attempt_id)

    if attempt is None:
        raise HTTPException(
            status_code=404,
            detail="Recovery attempt not found",
        )

    return RecoveryAttemptRecord.model_validate(attempt)


@router.get(
    "/incidents/{incident_id}/attempts",
    response_model=list[RecoveryAttemptRecord],
)
def incident_attempts(
    incident_id: int,
    db: DatabaseSession,
) -> list[RecoveryAttemptRecord]:
    if db.get(Incident, incident_id) is None:
        raise HTTPException(
            status_code=404,
            detail="Incident not found",
        )

    statement = (
        select(RecoveryAttempt)
        .where(RecoveryAttempt.incident_id == incident_id)
        .order_by(RecoveryAttempt.attempt_number)
    )

    return [RecoveryAttemptRecord.model_validate(attempt) for attempt in db.scalars(statement)]


@router.get(
    "/policies/{service_id}",
    response_model=RecoveryPolicyRecord,
)
def recovery_policy(
    service_id: int,
    db: DatabaseSession,
) -> RecoveryPolicyRecord:
    service = db.get(Service, service_id)

    if service is None:
        raise HTTPException(
            status_code=404,
            detail="Service not found",
        )

    settings = get_settings()

    return RecoveryPolicyRecord(
        service_id=service.id,
        service_name=service.name,
        unit_name=service.unit_name,
        globally_enabled=settings.recovery_enabled,
        service_enabled=service.enabled,
        auto_recover=service.auto_recover,
        allowlisted=(service.unit_name in ALLOWED_RECOVERY_UNITS),
        max_attempts=settings.recovery_max_attempts,
        cooldown_seconds=(settings.recovery_cooldown_seconds),
    )
