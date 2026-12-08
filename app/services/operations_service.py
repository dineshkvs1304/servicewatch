from datetime import UTC, datetime, timedelta
from typing import cast

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session

from app.models import (
    AuditLog,
    Deployment,
    HealthCheck,
    Host,
    Incident,
    RecoveryAttempt,
    Service,
    SystemMetric,
)
from app.schemas.metrics import MetricRecord
from app.schemas.operations import (
    AvailabilityReport,
    HealthHistoryItem,
    HealthHistoryPage,
    HostInventoryItem,
    InfrastructureOverview,
    MetricTrend,
    MetricTrendPoint,
    ServiceAvailability,
    StatusCount,
    TimelineEvent,
    TimelinePage,
)

ACTIVE_INCIDENT_STATES = (
    "open",
    "acknowledged",
    "recovering",
)


def calculate_availability(
    successful: int,
    total: int,
) -> float | None:
    if total < 0 or successful < 0 or successful > total:
        raise ValueError("Invalid health check counts")

    if total == 0:
        return None

    return round(successful / total * 100, 2)


def get_host_inventory(
    session: Session,
) -> list[HostInventoryItem]:
    statement = (
        select(
            Host,
            func.count(Service.id),
            func.count(Service.id).filter(Service.enabled.is_(True)),
        )
        .outerjoin(
            Service,
            Service.host_id == Host.id,
        )
        .group_by(Host.id)
        .order_by(Host.hostname)
    )

    return [
        HostInventoryItem(
            id=host.id,
            hostname=host.hostname,
            address=host.address,
            operating_system=host.operating_system,
            enabled=host.enabled,
            created_at=host.created_at,
            service_count=int(total),
            enabled_service_count=int(enabled),
        )
        for host, total, enabled in session.execute(statement)
    ]


def get_infrastructure_overview(
    session: Session,
) -> InfrastructureOverview:
    hosts = session.execute(
        select(
            func.count(Host.id),
            func.count(Host.id).filter(Host.enabled.is_(True)),
        )
    ).one()

    services = session.execute(
        select(
            func.count(Service.id),
            func.count(Service.id).filter(Service.enabled.is_(True)),
        )
    ).one()

    service_statuses = [
        StatusCount(status=status, count=int(count))
        for status, count in session.execute(
            select(
                Service.status,
                func.count(Service.id),
            )
            .where(Service.enabled.is_(True))
            .group_by(Service.status)
            .order_by(Service.status)
        )
    ]

    recovery_statuses = [
        StatusCount(status=status, count=int(count))
        for status, count in session.execute(
            select(
                RecoveryAttempt.status,
                func.count(RecoveryAttempt.id),
            )
            .group_by(RecoveryAttempt.status)
            .order_by(RecoveryAttempt.status)
        )
    ]

    deployment_statuses = [
        StatusCount(status=status, count=int(count))
        for status, count in session.execute(
            select(
                Deployment.status,
                func.count(Deployment.id),
            )
            .group_by(Deployment.status)
            .order_by(Deployment.status)
        )
    ]

    latest_statement = (
        select(SystemMetric)
        .join(Host, Host.id == SystemMetric.host_id)
        .where(Host.enabled.is_(True))
        .ext(distinct_on(SystemMetric.host_id))
        .order_by(
            SystemMetric.host_id,
            SystemMetric.recorded_at.desc(),
            SystemMetric.id.desc(),
        )
    )

    latest_metrics = [
        MetricRecord.model_validate(metric) for metric in session.scalars(latest_statement)
    ]

    active_incidents = session.scalar(
        select(func.count(Incident.id)).where(Incident.status.in_(ACTIVE_INCIDENT_STATES))
    )

    return InfrastructureOverview(
        generated_at=datetime.now(UTC),
        total_hosts=int(hosts[0]),
        enabled_hosts=int(hosts[1]),
        total_services=int(services[0]),
        monitored_services=int(services[1]),
        service_statuses=service_statuses,
        active_incidents=int(active_incidents or 0),
        total_incidents=int(session.scalar(select(func.count(Incident.id))) or 0),
        recovery_attempts=sum(item.count for item in recovery_statuses),
        recovery_statuses=recovery_statuses,
        total_deployments=sum(item.count for item in deployment_statuses),
        deployment_statuses=deployment_statuses,
        stored_metrics=int(session.scalar(select(func.count(SystemMetric.id))) or 0),
        stored_health_checks=int(session.scalar(select(func.count(HealthCheck.id))) or 0),
        latest_metrics=latest_metrics,
    )


def get_availability_report(
    session: Session,
    hours: int = 24,
) -> AvailabilityReport:
    now = datetime.now(UTC)
    cutoff = now - timedelta(hours=hours)

    statistics = (
        select(
            HealthCheck.service_id.label("service_id"),
            HealthCheck.check_type.label("check_type"),
            func.count(HealthCheck.id).label("total"),
            func.count(HealthCheck.id).filter(HealthCheck.success.is_(True)).label("successful"),
            func.max(HealthCheck.checked_at).label("last_checked"),
        )
        .where(
            HealthCheck.checked_at >= cutoff,
            HealthCheck.checked_at <= now,
        )
        .group_by(
            HealthCheck.service_id,
            HealthCheck.check_type,
        )
        .subquery()
    )

    statement = (
        select(
            Service,
            statistics.c.total,
            statistics.c.successful,
            statistics.c.last_checked,
        )
        .outerjoin(
            statistics,
            (statistics.c.service_id == Service.id)
            & (statistics.c.check_type == Service.check_type),
        )
        .order_by(Service.name)
    )

    items: list[ServiceAvailability] = []

    for row in session.execute(statement):
        service = cast(Service, row[0])
        total = cast(int | None, row[1])
        successful = cast(int | None, row[2])
        last_checked = cast(datetime | None, row[3])

        total_count = total or 0
        successful_count = successful or 0

        items.append(
            ServiceAvailability(
                service_id=service.id,
                service_name=service.name,
                enabled=service.enabled,
                check_type=service.check_type,
                window_hours=hours,
                total_checks=total_count,
                successful_checks=successful_count,
                failed_checks=total_count - successful_count,
                availability_percent=calculate_availability(
                    successful_count,
                    total_count,
                ),
                last_checked_at=last_checked,
            )
        )

    return AvailabilityReport(
        generated_at=now,
        window_start=cutoff,
        window_hours=hours,
        services=items,
    )


def rounded(value: float | None) -> float | None:
    if value is None:
        return None

    return round(float(value), 2)


def get_metric_trend(
    session: Session,
    host_id: int,
    hours: int,
    limit: int,
) -> MetricTrend:
    now = datetime.now(UTC)
    cutoff = now - timedelta(hours=hours)

    filters = (
        SystemMetric.host_id == host_id,
        SystemMetric.recorded_at >= cutoff,
        SystemMetric.recorded_at <= now,
    )

    summary = session.execute(
        select(
            func.count(SystemMetric.id),
            func.avg(SystemMetric.cpu_percent),
            func.max(SystemMetric.cpu_percent),
            func.avg(SystemMetric.memory_percent),
            func.max(SystemMetric.memory_percent),
            func.avg(SystemMetric.disk_percent),
        ).where(*filters)
    ).one()

    statement = (
        select(SystemMetric)
        .where(*filters)
        .order_by(
            SystemMetric.recorded_at.desc(),
            SystemMetric.id.desc(),
        )
        .limit(limit)
    )

    records = list(session.scalars(statement))
    records.reverse()

    points = [
        MetricTrendPoint(
            recorded_at=record.recorded_at,
            cpu_percent=record.cpu_percent,
            memory_percent=record.memory_percent,
            disk_percent=record.disk_percent,
            load_average=record.load_average,
        )
        for record in records
    ]

    return MetricTrend(
        host_id=host_id,
        window_hours=hours,
        total_records=int(summary[0]),
        returned_records=len(points),
        average_cpu_percent=rounded(summary[1]),
        peak_cpu_percent=rounded(summary[2]),
        average_memory_percent=rounded(summary[3]),
        peak_memory_percent=rounded(summary[4]),
        average_disk_percent=rounded(summary[5]),
        points=points,
    )


def get_timeline(
    session: Session,
    limit: int,
    offset: int,
    resource_type: str | None = None,
    outcome: str | None = None,
) -> TimelinePage:
    statement = select(AuditLog)
    count_statement = select(func.count(AuditLog.id))

    if resource_type is not None:
        condition = AuditLog.resource_type == resource_type

        statement = statement.where(condition)
        count_statement = count_statement.where(condition)

    if outcome is not None:
        condition = AuditLog.outcome == outcome

        statement = statement.where(condition)
        count_statement = count_statement.where(condition)

    total = int(session.scalar(count_statement) or 0)

    statement = (
        statement.order_by(
            AuditLog.created_at.desc(),
            AuditLog.id.desc(),
        )
        .offset(offset)
        .limit(limit)
    )

    items = [TimelineEvent.model_validate(event) for event in session.scalars(statement)]

    return TimelinePage(
        total=total,
        limit=limit,
        offset=offset,
        has_more=offset + len(items) < total,
        items=items,
    )


def get_health_history(
    session: Session,
    service_id: int,
    limit: int,
    offset: int,
    success: bool | None = None,
    check_type: str | None = None,
) -> HealthHistoryPage:
    statement = select(HealthCheck).where(HealthCheck.service_id == service_id)

    count_statement = select(func.count(HealthCheck.id)).where(HealthCheck.service_id == service_id)

    if success is not None:
        condition = HealthCheck.success.is_(success)

        statement = statement.where(condition)
        count_statement = count_statement.where(condition)

    if check_type is not None:
        type_condition = HealthCheck.check_type == check_type

        statement = statement.where(type_condition)
        count_statement = count_statement.where(type_condition)

    total = int(session.scalar(count_statement) or 0)

    statement = (
        statement.order_by(
            HealthCheck.checked_at.desc(),
            HealthCheck.id.desc(),
        )
        .offset(offset)
        .limit(limit)
    )

    items = [HealthHistoryItem.model_validate(record) for record in session.scalars(statement)]

    return HealthHistoryPage(
        total=total,
        limit=limit,
        offset=offset,
        has_more=offset + len(items) < total,
        items=items,
    )
