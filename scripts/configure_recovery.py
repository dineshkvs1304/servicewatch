import argparse
import socket

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models import Host, Service
from app.recovery.policy import ALLOWED_RECOVERY_UNITS


def main() -> None:
    parser = argparse.ArgumentParser(description="Configure service recovery policy")

    parser.add_argument(
        "service",
        choices=["Nginx"],
    )

    parser.add_argument(
        "action",
        choices=["enable", "disable"],
    )

    args = parser.parse_args()

    with SessionLocal.begin() as session:
        service = session.scalar(
            select(Service)
            .join(Host, Host.id == Service.host_id)
            .where(
                Service.name == args.service,
                Host.hostname == socket.gethostname(),
            )
            .with_for_update(of=Service)
        )

        if service is None:
            raise SystemExit("Service not found")

        if service.unit_name not in ALLOWED_RECOVERY_UNITS:
            raise SystemExit("Service is not allowlisted")

        service.auto_recover = args.action == "enable"

        print(f"Service: {service.name}")
        print(f"Unit: {service.unit_name}")
        print(f"Automatic recovery: {service.auto_recover}")


if __name__ == "__main__":
    main()
