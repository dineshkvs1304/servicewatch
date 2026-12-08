import socket

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models import Host, Service


def main() -> None:
    with SessionLocal.begin() as session:
        host = session.scalar(select(Host).where(Host.hostname == socket.gethostname()))

        if host is None:
            raise SystemExit("Local host is not registered")

        service = session.scalar(
            select(Service).where(
                Service.host_id == host.id,
                Service.name == "Deployment Demo",
            )
        )

        if service is None:
            service = Service(
                host_id=host.id,
                name="Deployment Demo",
                unit_name="nginx.service",
                check_type="http",
                target="http://127.0.0.1:8081/health.json",
                port=8081,
                enabled=False,
                auto_recover=False,
                status="unknown",
            )

            session.add(service)
            session.flush()

        print(f"Deployment target ID: {service.id}")
        print(f"Deployment target: {service.name}")


if __name__ == "__main__":
    main()
