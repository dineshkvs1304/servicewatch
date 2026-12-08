from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.authorization import require_operator
from app.core.security import Principal
from app.db.session import get_db
from app.models import AuditLog, Incident
from app.schemas.incidents import (
    AcknowledgeIncidentRequest,
    IncidentAuditRecord,
    IncidentRecord,
    IncidentSeverity,
    IncidentStatistics,
    IncidentStatus,
)
from app.services.incident_service import (
    IncidentNotFoundError,
    IncidentStateError,
    acknowledge_incident,
    get_incident_statistics,
)

router = APIRouter(
    prefix="/api/v1/incidents",
    tags=["Incident Management"],
)

DatabaseSession = Annotated[Session, Depends(get_db)]
OperatorPrincipal = Annotated[Principal, Depends(require_operator)]


@router.get("", response_model=list[IncidentRecord])
def list_incidents(
    db: DatabaseSession,
    status: IncidentStatus | None = None,
    severity: IncidentSeverity | None = None,
    service_id: int | None = None,
    limit: Annotated[int, Query(ge=1, le=1000)] = 100,
) -> list[IncidentRecord]:
    statement = select(Incident)

    if status is not None:
        statement = statement.where(Incident.status == status)

    if severity is not None:
        statement = statement.where(Incident.severity == severity)

    if service_id is not None:
        statement = statement.where(Incident.service_id == service_id)

    statement = statement.order_by(
        Incident.detected_at.desc(),
        Incident.id.desc(),
    ).limit(limit)

    return [IncidentRecord.model_validate(incident) for incident in db.scalars(statement)]


@router.get(
    "/statistics",
    response_model=IncidentStatistics,
)
def incident_statistics(
    db: DatabaseSession,
) -> IncidentStatistics:
    return get_incident_statistics(db)


@router.get(
    "/{incident_id}",
    response_model=IncidentRecord,
)
def incident_details(
    incident_id: int,
    db: DatabaseSession,
) -> IncidentRecord:
    incident = db.get(Incident, incident_id)

    if incident is None:
        raise HTTPException(
            status_code=404,
            detail="Incident not found",
        )

    return IncidentRecord.model_validate(incident)


@router.post(
    "/{incident_id}/acknowledge",
    response_model=IncidentRecord,
)
def acknowledge(
    incident_id: int,
    request: AcknowledgeIncidentRequest,
    db: DatabaseSession,
    principal: OperatorPrincipal,
) -> IncidentRecord:
    """Acknowledge an incident using the authenticated operator identity.

    The request body is retained for compatibility with existing clients.
    Its actor field is never trusted as the audit identity.
    """
    try:
        incident = acknowledge_incident(
            db,
            incident_id,
            principal.username,
        )

        db.commit()

    except IncidentNotFoundError as exc:
        db.rollback()

        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc

    except IncidentStateError as exc:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc

    return IncidentRecord.model_validate(incident)


@router.get(
    "/{incident_id}/audit",
    response_model=list[IncidentAuditRecord],
)
def incident_audit(
    incident_id: int,
    db: DatabaseSession,
) -> list[IncidentAuditRecord]:
    if db.get(Incident, incident_id) is None:
        raise HTTPException(
            status_code=404,
            detail="Incident not found",
        )

    statement = (
        select(AuditLog)
        .where(
            AuditLog.resource_type == "incident",
            AuditLog.resource_id == str(incident_id),
        )
        .order_by(
            AuditLog.created_at,
            AuditLog.id,
        )
    )

    return [IncidentAuditRecord.model_validate(event) for event in db.scalars(statement)]
