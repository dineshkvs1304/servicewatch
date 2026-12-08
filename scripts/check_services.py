from app.core.config import get_settings
from app.db.session import SessionLocal
from app.monitoring.service import ServiceMonitor
from app.services.service_monitor import check_registered_services


def main() -> None:
    settings = get_settings()

    monitor = ServiceMonitor(
        timeout=settings.check_timeout_seconds,
    )

    with SessionLocal.begin() as session:
        snapshots = check_registered_services(
            session,
            monitor,
        )

    print("=== SERVICEWATCH SERVICE INSPECTION ===")

    for snapshot in snapshots:
        print(
            f"{snapshot.unit_name:<24} "
            f"{snapshot.status:<12} "
            f"PID={snapshot.main_pid:<8} "
            f"Restarts={snapshot.restart_count:<4} "
            f"{snapshot.latency_ms:.2f} ms"
        )

    healthy = sum(snapshot.status == "healthy" for snapshot in snapshots)

    print(f"\nTotal services: {len(snapshots)}")
    print(f"Healthy services: {healthy}")
    print(f"Other states: {len(snapshots) - healthy}")
    print("Service checks saved successfully.")


if __name__ == "__main__":
    main()
