from app.core.config import get_settings
from app.db.session import SessionLocal
from app.monitoring.network import NetworkMonitor
from app.monitoring.service import ServiceMonitor
from app.services.network_service import check_combined_services


def main() -> None:
    timeout = get_settings().check_timeout_seconds

    with SessionLocal.begin() as session:
        results = check_combined_services(
            session,
            ServiceMonitor(timeout),
            NetworkMonitor(timeout),
        )

    print("=== SERVICEWATCH NETWORK INSPECTION ===")

    for result in results:
        print(f"\nService: {result.service_name}")
        print(f"Systemd: {result.systemd_status}")
        print(f"Overall: {result.overall_status}")

        if result.network is not None:
            network = result.network

            print(f"Check: {network.check_type}")
            print(f"Success: {network.success}")
            print(f"Latency: {network.latency_ms:.2f} ms")
            print(f"Message: {network.message}")

    print("\nCombined health checks saved successfully.")


if __name__ == "__main__":
    main()
