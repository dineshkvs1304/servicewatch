from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import HealthCheck, Service
from app.monitoring.network import NetworkMonitor
from app.monitoring.service import ServiceMonitor
from app.schemas.network import (
    CombinedServiceHealth,
    NetworkCheckResult,
)
from app.services.incident_service import evaluate_incident
from app.services.service_monitor import (
    get_registered_services,
    persist_service_check,
)


def run_network_check(
    service: Service,
    monitor: NetworkMonitor,
) -> NetworkCheckResult | None:
    if service.check_type == "http" and service.target:
        return monitor.check_http(service.target)

    if service.check_type == "tcp" and service.target and service.port is not None:
        return monitor.check_tcp(
            service.target,
            service.port,
        )

    if service.check_type == "dns" and service.target:
        return monitor.check_dns(service.target)

    return None


def evaluate_health(
    systemd_status: str,
    network: NetworkCheckResult | None,
) -> str:
    if systemd_status in {"failed", "inactive"}:
        return systemd_status

    if network is not None and not network.success:
        return "degraded"

    if systemd_status != "healthy":
        return systemd_status

    if network is None:
        return "unknown"

    return "healthy"


def inspect_service_health(
    service: Service,
    system_monitor: ServiceMonitor,
    network_monitor: NetworkMonitor,
) -> CombinedServiceHealth:
    systemd = system_monitor.inspect(service.unit_name)
    network = run_network_check(
        service,
        network_monitor,
    )

    return CombinedServiceHealth(
        service_id=service.id,
        service_name=service.name,
        systemd_status=systemd.status,
        network=network,
        overall_status=evaluate_health(
            systemd.status,
            network,
        ),
        checked_at=datetime.now(UTC),
    )


def persist_network_check(
    session: Session,
    service: Service,
    result: NetworkCheckResult,
) -> HealthCheck:
    message = result.message

    if result.failure_type:
        message = f"{result.failure_type}: {message}"

    check = HealthCheck(
        service_id=service.id,
        check_type=result.check_type,
        success=result.success,
        latency_ms=result.latency_ms,
        message=message,
        checked_at=result.checked_at,
    )

    session.add(check)
    session.flush()

    return check


def check_combined_services(
    session: Session,
    system_monitor: ServiceMonitor,
    network_monitor: NetworkMonitor,
) -> list[CombinedServiceHealth]:
    settings = get_settings()

    results: list[CombinedServiceHealth] = []

    for service in get_registered_services(session):
        systemd = system_monitor.inspect(service.unit_name)

        persist_service_check(
            session,
            service,
            systemd,
        )

        network = run_network_check(
            service,
            network_monitor,
        )

        if network is not None:
            persist_network_check(
                session,
                service,
                network,
            )

        overall = evaluate_health(
            systemd.status,
            network,
        )

        service.status = overall
        checked_at = datetime.now(UTC)

        network_message = network.message if network is not None else "Network check not configured"

        message = f"Systemd={systemd.status}; Network={network_message}; Overall={overall}"

        evaluate_incident(
            session=session,
            service=service,
            overall_status=overall,
            message=message,
            checked_at=checked_at,
            failure_threshold=(settings.incident_failure_threshold),
            resolution_threshold=(settings.incident_resolution_threshold),
        )

        results.append(
            CombinedServiceHealth(
                service_id=service.id,
                service_name=service.name,
                systemd_status=systemd.status,
                network=network,
                overall_status=overall,
                checked_at=checked_at,
            )
        )

    session.flush()

    return results
