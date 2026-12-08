import socket

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Host, SystemMetric
from app.monitoring.system import SystemMonitor
from app.schemas.metrics import SystemSnapshot


class HostNotRegisteredError(RuntimeError):
    pass


def get_local_host(session: Session) -> Host:
    hostname = socket.gethostname()

    host = session.scalar(
        select(Host).where(
            Host.hostname == hostname,
            Host.enabled.is_(True),
        )
    )

    if host is None:
        raise HostNotRegisteredError(f"No enabled host registered for {hostname}")

    return host


def persist_snapshot(
    session: Session,
    host_id: int,
    snapshot: SystemSnapshot,
) -> SystemMetric:
    metric = SystemMetric(
        host_id=host_id,
        cpu_percent=snapshot.cpu.utilization,
        memory_percent=snapshot.memory.utilization,
        disk_percent=snapshot.disk.utilization,
        load_average=snapshot.cpu.load_1m,
        uptime_seconds=snapshot.uptime_seconds,
        recorded_at=snapshot.collected_at,
    )

    session.add(metric)
    session.flush()

    return metric


def collect_and_store(
    session: Session,
    monitor: SystemMonitor | None = None,
) -> SystemMetric:
    monitor = monitor or SystemMonitor()
    snapshot = monitor.collect()
    host = get_local_host(session)

    return persist_snapshot(
        session=session,
        host_id=host.id,
        snapshot=snapshot,
    )


def get_metric_history(
    session: Session,
    host_id: int,
    limit: int = 100,
) -> list[SystemMetric]:
    statement = (
        select(SystemMetric)
        .where(SystemMetric.host_id == host_id)
        .order_by(
            SystemMetric.recorded_at.desc(),
            SystemMetric.id.desc(),
        )
        .limit(limit)
    )

    return list(session.scalars(statement).all())


def get_latest_metric(
    session: Session,
    host_id: int,
) -> SystemMetric | None:
    return session.scalar(
        select(SystemMetric)
        .where(SystemMetric.host_id == host_id)
        .order_by(
            SystemMetric.recorded_at.desc(),
            SystemMetric.id.desc(),
        )
        .limit(1)
    )
