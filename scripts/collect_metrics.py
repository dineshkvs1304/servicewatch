from app.db.session import SessionLocal
from app.services.metrics_service import collect_and_store


def main() -> None:
    with SessionLocal.begin() as session:
        metric = collect_and_store(session)

        print("=== SYSTEM METRIC COLLECTED ===")
        print(f"Metric ID: {metric.id}")
        print(f"Host ID: {metric.host_id}")
        print(f"CPU: {metric.cpu_percent:.2f}%")
        print(f"Memory: {metric.memory_percent:.2f}%")
        print(f"Disk: {metric.disk_percent:.2f}%")
        print(f"Load average: {metric.load_average:.2f}")
        print(f"Uptime: {metric.uptime_seconds:.2f} seconds")
        print(f"Recorded at: {metric.recorded_at}")

    print("Metric saved successfully.")


if __name__ == "__main__":
    main()
