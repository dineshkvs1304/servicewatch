import platform
import socket

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models import Host, Service

SERVICES = [
    {
        "name": "Nginx",
        "unit_name": "nginx.service",
        "check_type": "http",
        "target": "http://127.0.0.1",
        "port": 80,
    },
    {
        "name": "PostgreSQL",
        "unit_name": "postgresql.service",
        "check_type": "tcp",
        "target": "127.0.0.1",
        "port": 5432,
    },
    {
        "name": "SSH",
        "unit_name": "ssh.service",
        "check_type": "tcp",
        "target": "127.0.0.1",
        "port": 22,
    },
]


def seed() -> None:
    hostname = socket.gethostname()

    with SessionLocal.begin() as session:
        host = session.scalar(select(Host).where(Host.hostname == hostname))

        if host is None:
            host = Host(
                hostname=hostname,
                address="127.0.0.1",
                operating_system=platform.system(),
            )
            session.add(host)
            session.flush()
            print(f"Registered host: {hostname}")
        else:
            print(f"Host already registered: {hostname}")

        for config in SERVICES:
            service = session.scalar(
                select(Service).where(
                    Service.host_id == host.id,
                    Service.name == config["name"],
                )
            )

            if service is not None:
                print(f"Service already registered: {service.name}")
                continue

            service = Service(
                host_id=host.id,
                name=config["name"],
                unit_name=config["unit_name"],
                check_type=config["check_type"],
                target=config["target"],
                port=config["port"],
                auto_recover=False,
            )

            session.add(service)
            print(f"Registered service: {service.name}")

    print("Infrastructure seed completed.")


if __name__ == "__main__":
    seed()
