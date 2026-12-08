from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.deployment.releases import ReleaseManager
from app.deployment.settings import (
    get_deployment_settings,
)
from app.models import AuditLog, Deployment
from app.schemas.deployments import (
    ActiveRelease,
    DeploymentRecord,
    DeploymentStatistics,
)
from app.schemas.incidents import IncidentAuditRecord
from app.services.deployment_service import (
    create_verifier,
    get_deployment_statistics,
)

router = APIRouter(
    prefix="/api/v1/deployments",
    tags=["Deployment Management"],
)

DatabaseSession = Annotated[Session, Depends(get_db)]


@router.get(
    "",
    response_model=list[DeploymentRecord],
)
def list_deployments(
    db: DatabaseSession,
    status: str | None = None,
    limit: Annotated[int, Query(ge=1, le=1000)] = 100,
) -> list[DeploymentRecord]:
    statement = select(Deployment)

    if status is not None:
        statement = statement.where(Deployment.status == status)

    statement = statement.order_by(
        Deployment.started_at.desc(),
        Deployment.id.desc(),
    ).limit(limit)

    return [DeploymentRecord.model_validate(item) for item in db.scalars(statement)]


@router.get(
    "/statistics",
    response_model=DeploymentStatistics,
)
def deployment_statistics() -> DeploymentStatistics:
    return get_deployment_statistics()


@router.get(
    "/active",
    response_model=ActiveRelease,
)
def active_release() -> ActiveRelease:
    settings = get_deployment_settings()

    manager = ReleaseManager(settings.root)

    version = manager.current_version()

    if version is None:
        return ActiveRelease(
            version=None,
            healthy=False,
            message="No active release",
        )

    result = create_verifier().verify(version)

    return ActiveRelease(
        version=version,
        healthy=result.success,
        message=result.message,
    )


@router.get(
    "/{deployment_id}",
    response_model=DeploymentRecord,
)
def deployment_details(
    deployment_id: int,
    db: DatabaseSession,
) -> DeploymentRecord:
    deployment = db.get(
        Deployment,
        deployment_id,
    )

    if deployment is None:
        raise HTTPException(
            status_code=404,
            detail="Deployment not found",
        )

    return DeploymentRecord.model_validate(deployment)


@router.get(
    "/{deployment_id}/audit",
    response_model=list[IncidentAuditRecord],
)
def deployment_audit(
    deployment_id: int,
    db: DatabaseSession,
) -> list[IncidentAuditRecord]:
    if db.get(Deployment, deployment_id) is None:
        raise HTTPException(
            status_code=404,
            detail="Deployment not found",
        )

    statement = (
        select(AuditLog)
        .where(
            AuditLog.resource_type == "deployment",
            AuditLog.resource_id == str(deployment_id),
        )
        .order_by(
            AuditLog.created_at,
            AuditLog.id,
        )
    )

    return [IncidentAuditRecord.model_validate(event) for event in db.scalars(statement)]
