from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.incidents.engine import (
    ACTIVE_INCIDENT_STATES,
    classify_severity,
    consecutive_observations,
    should_escalate,
    should_open_incident,
    should_resolve_incident,
)
from app.models import AuditLog, HealthCheck, Incident, Service
from app.schemas.incidents import IncidentStatistics


class IncidentNotFoundError(RuntimeError):
    pass


class IncidentStateError(RuntimeError):
    pass


def write_incident_audit(
    session: Session,
    incident: Incident,
    action: str,
    actor: str,
    details: dict[str, object],
) -> None:
    session.add(
        AuditLog(
            actor=actor,
            action=action,
            resource_type="incident",
            resource_id=str(incident.id),
            outcome="success",
            details=details,
        )
    )


def get_active_incident(
    session: Session,
    service_id: int,
) -> Incident | None:
    return session.scalar(
        select(Incident)
        .where(
            Incident.service_id == service_id,
            Incident.status.in_(ACTIVE_INCIDENT_STATES),
        )
        .with_for_update()
    )


def record_combined_observation(
    session: Session,
    service: Service,
    overall_status: str,
    message: str,
    checked_at: datetime,
) -> HealthCheck:
    observation = HealthCheck(
        service_id=service.id,
        check_type="combined",
        success=overall_status == "healthy",
        latency_ms=None,
        message=message[:1000],
        checked_at=checked_at,
    )

    session.add(observation)
    session.flush()

    return observation


def get_recent_observations(
    session: Session,
    service_id: int,
    limit: int,
) -> list[HealthCheck]:
    statement = (
        select(HealthCheck)
        .where(
            HealthCheck.service_id == service_id,
            HealthCheck.check_type == "combined",
        )
        .order_by(
            HealthCheck.checked_at.desc(),
            HealthCheck.id.desc(),
        )
        .limit(limit)
    )

    return list(session.scalars(statement))


def evaluate_incident(
    session: Session,
    service: Service,
    overall_status: str,
    message: str,
    checked_at: datetime,
    failure_threshold: int = 2,
    resolution_threshold: int = 2,
) -> Incident | None:
    session.execute(
        select(Service.id).where(Service.id == service.id).with_for_update()
    ).scalar_one()

    record_combined_observation(
        session,
        service,
        overall_status,
        message,
        checked_at,
    )

    observations = get_recent_observations(
        session,
        service.id,
        max(
            failure_threshold,
            resolution_threshold,
        ),
    )

    outcomes = [observation.success for observation in observations]

    incident = get_active_incident(
        session,
        service.id,
    )

    if overall_status == "healthy":
        if incident is not None and should_resolve_incident(
            outcomes,
            resolution_threshold,
        ):
            incident.status = "resolved"
            incident.resolved_at = checked_at
            incident.resolution = (
                f"Service health restored after {resolution_threshold} successful checks"
            )

            write_incident_audit(
                session,
                incident,
                "incident.resolved",
                "monitoring-worker",
                {
                    "service_id": service.id,
                    "resolution": incident.resolution,
                },
            )

        return incident

    severity = classify_severity(
        overall_status,
        service.name,
    )

    if incident is not None:
        incident.failure_count += 1

        if should_escalate(
            incident.severity,
            severity,
        ):
            previous = incident.severity
            incident.severity = severity

            write_incident_audit(
                session,
                incident,
                "incident.escalated",
                "monitoring-worker",
                {
                    "previous_severity": previous,
                    "new_severity": severity,
                },
            )

        return incident

    if not should_open_incident(
        outcomes,
        failure_threshold,
    ):
        return None

    first_failure = observations[failure_threshold - 1].checked_at

    detection_delay = max(
        0.0,
        (checked_at - first_failure).total_seconds(),
    )

    incident = Incident(
        service_id=service.id,
        title=f"{service.name} availability incident",
        description=message[:1000],
        severity=severity,
        status="open",
        failure_count=consecutive_observations(
            outcomes,
            expected=False,
        ),
        detected_at=checked_at,
    )

    session.add(incident)
    session.flush()

    write_incident_audit(
        session,
        incident,
        "incident.created",
        "monitoring-worker",
        {
            "service_id": service.id,
            "severity": severity,
            "first_observed_failure": (first_failure.isoformat()),
            "detection_delay_seconds": detection_delay,
        },
    )

    return incident


def acknowledge_incident(
    session: Session,
    incident_id: int,
    actor: str,
) -> Incident:
    incident = session.scalar(select(Incident).where(Incident.id == incident_id).with_for_update())

    if incident is None:
        raise IncidentNotFoundError("Incident not found")

    if incident.status != "open":
        raise IncidentStateError("Only open incidents can be acknowledged")

    incident.status = "acknowledged"
    incident.acknowledged_at = datetime.now(UTC)

    write_incident_audit(
        session,
        incident,
        "incident.acknowledged",
        actor,
        {"status": "acknowledged"},
    )

    session.flush()

    return incident


def get_incident_statistics(
    session: Session,
) -> IncidentStatistics:
    incidents = list(session.scalars(select(Incident)))

    resolved = [incident for incident in incidents if incident.status == "resolved"]

    active = [incident for incident in incidents if incident.status in ACTIVE_INCIDENT_STATES]

    resolution_times = [
        max(
            0.0,
            (incident.resolved_at - incident.detected_at).total_seconds(),
        )
        for incident in resolved
        if incident.resolved_at is not None
    ]

    creation_events = session.scalars(
        select(AuditLog).where(
            AuditLog.resource_type == "incident",
            AuditLog.action == "incident.created",
        )
    )

    detection_delays: list[float] = []

    for event in creation_events:
        value = event.details.get("detection_delay_seconds")

        if isinstance(value, (int, float)):
            detection_delays.append(float(value))

    return IncidentStatistics(
        total_incidents=len(incidents),
        active_incidents=len(active),
        resolved_incidents=len(resolved),
        critical_incidents=sum(incident.severity == "critical" for incident in incidents),
        high_incidents=sum(incident.severity == "high" for incident in incidents),
        medium_incidents=sum(incident.severity == "medium" for incident in incidents),
        mttr_seconds=(
            round(
                sum(resolution_times) / len(resolution_times),
                2,
            )
            if resolution_times
            else None
        ),
        mean_observed_detection_delay_seconds=(
            round(
                sum(detection_delays) / len(detection_delays),
                2,
            )
            if detection_delays
            else None
        ),
    )
