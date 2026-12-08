import logging
import signal
from threading import Event

from apscheduler.schedulers.background import BackgroundScheduler

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.session import SessionLocal
from app.monitoring.network import NetworkMonitor
from app.monitoring.service import ServiceMonitor
from app.services.metrics_service import collect_and_store
from app.services.network_service import check_combined_services
from app.services.recovery_service import run_recovery_cycle

logger = logging.getLogger("servicewatch.monitor")


def collect_metrics_job() -> None:
    try:
        with SessionLocal.begin() as session:
            metric = collect_and_store(session)

            metric_id = metric.id
            cpu = metric.cpu_percent
            memory = metric.memory_percent
            disk = metric.disk_percent

        logger.info(
            "Metric %s saved | CPU %.2f%% | Memory %.2f%% | Disk %.2f%%",
            metric_id,
            cpu,
            memory,
            disk,
        )

    except Exception:
        logger.exception("System metric collection failed")


def check_services_job() -> None:
    try:
        timeout = get_settings().check_timeout_seconds

        with SessionLocal.begin() as session:
            results = check_combined_services(
                session,
                ServiceMonitor(timeout),
                NetworkMonitor(timeout),
            )

        for result in results:
            level = logging.INFO if result.overall_status == "healthy" else logging.WARNING

            network = result.network

            logger.log(
                level,
                "Service %s | Systemd=%s | Network=%s | Overall=%s | Latency=%s",
                result.service_name,
                result.systemd_status,
                network.success if network else "unconfigured",
                result.overall_status,
                network.latency_ms if network else None,
            )

        logger.info(
            "Completed combined inspection of %s services",
            len(results),
        )

        successful = run_recovery_cycle()

        if successful:
            logger.info(
                "Successful recovery attempts: %s",
                successful,
            )

    except Exception:
        logger.exception("Combined service inspection failed")


def main() -> None:
    configure_logging()

    settings = get_settings()
    stop_event = Event()

    def request_shutdown(
        signum: int,
        frame: object,
    ) -> None:
        stop_event.set()

    signal.signal(signal.SIGINT, request_shutdown)
    signal.signal(signal.SIGTERM, request_shutdown)

    scheduler = BackgroundScheduler(timezone="UTC")

    jobs = (
        ("system_metrics", collect_metrics_job),
        ("service_checks", check_services_job),
    )

    for job_id, handler in jobs:
        scheduler.add_job(
            handler,
            trigger="interval",
            seconds=settings.monitor_interval_seconds,
            id=job_id,
            max_instances=1,
            coalesce=True,
            misfire_grace_time=10,
            replace_existing=True,
        )

    logger.info(
        "Monitoring worker started with %s-second interval",
        settings.monitor_interval_seconds,
    )

    logger.info(
        "Automatic recovery enabled: %s",
        settings.recovery_enabled,
    )

    scheduler.start(paused=True)

    try:
        collect_metrics_job()
        check_services_job()
        scheduler.resume()
        stop_event.wait()

    finally:
        scheduler.shutdown(wait=True)
        logger.info("Monitoring worker stopped")


if __name__ == "__main__":
    main()
