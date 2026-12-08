import json
from collections.abc import Generator
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.db.session import SessionLocal
from app.deployment.artifacts import (
    calculate_checksum,
    load_artifact,
)
from app.deployment.releases import ReleaseManager
from app.deployment.settings import DeploymentSettings
from app.deployment.verifier import VerificationResult
from app.main import app
from app.models import AuditLog, Deployment, Host, Service
from app.services.deployment_service import deploy_release

pytestmark = pytest.mark.integration

client = TestClient(app)


def create_artifact(
    directory: Path,
    version: str,
) -> tuple[Path, str]:
    payload = {
        "version": version,
        "index_html": "<h1>Deployment test</h1>",
        "health": {
            "status": "healthy",
            "version": version,
        },
    }

    content = json.dumps(payload).encode()

    path = directory / f"{version}.json"
    path.write_bytes(content)

    return path, calculate_checksum(content)


@pytest.fixture
def isolated_deployment(
    tmp_path: Path,
) -> Generator[ReleaseManager, None, None]:
    hostname = f"deployment-test-{uuid4().hex}"

    with SessionLocal.begin() as session:
        host = Host(
            hostname=hostname,
            address="127.0.0.1",
            operating_system="Linux",
            enabled=True,
        )

        session.add(host)
        session.flush()

        service = Service(
            host_id=host.id,
            name="Deployment Demo",
            unit_name="nginx.service",
            check_type="http",
            target="http://127.0.0.1:8081",
            port=8081,
            enabled=False,
            auto_recover=False,
        )

        session.add(service)
        session.flush()

        host_id = host.id
        service_id = service.id

    manager = ReleaseManager(tmp_path / "releases-root")

    path, checksum = create_artifact(
        tmp_path,
        "0.0.0",
    )

    manager.stage(load_artifact(path, checksum))

    manager.activate("0.0.0")

    settings = DeploymentSettings(
        root=manager.root,
        verification_attempts=1,
        verification_interval_seconds=0,
    )

    try:
        with (
            patch(
                "app.services.deployment_service.socket.gethostname",
                return_value=hostname,
            ),
            patch(
                "app.services.deployment_service.get_deployment_settings",
                return_value=settings,
            ),
        ):
            yield manager

    finally:
        with SessionLocal.begin() as session:
            deployment_ids = list(
                session.scalars(select(Deployment.id).where(Deployment.service_id == service_id))
            )

            session.execute(
                delete(AuditLog).where(
                    AuditLog.resource_type == "deployment",
                    AuditLog.resource_id.in_([str(item) for item in deployment_ids]),
                )
            )

            session.execute(delete(Deployment).where(Deployment.service_id == service_id))

            session.execute(delete(Service).where(Service.id == service_id))

            session.execute(delete(Host).where(Host.id == host_id))


def test_successful_deployment(
    isolated_deployment: ReleaseManager,
    tmp_path: Path,
) -> None:
    path, checksum = create_artifact(
        tmp_path,
        "1.0.0",
    )

    with patch(
        "app.deployment.verifier.DeploymentVerifier.verify",
        return_value=VerificationResult(
            True,
            "Verified",
            1,
        ),
    ):
        deployment_id, status = deploy_release(
            path,
            checksum,
        )

    assert status == "successful"
    assert isolated_deployment.current_version() == "1.0.0"

    with SessionLocal() as session:
        record = session.get(
            Deployment,
            deployment_id,
        )

        assert record is not None
        assert record.status == "successful"
        assert record.finished_at is not None


def test_automatic_rollback(
    isolated_deployment: ReleaseManager,
    tmp_path: Path,
) -> None:
    path, checksum = create_artifact(
        tmp_path,
        "1.0.0",
    )

    with patch(
        "app.deployment.verifier.DeploymentVerifier.verify",
        side_effect=[
            VerificationResult(True, "Preflight", 1),
            VerificationResult(False, "Unhealthy", 1),
            VerificationResult(True, "Restored", 1),
        ],
    ):
        _, status = deploy_release(path, checksum)

    assert status == "rolled_back"

    assert isolated_deployment.current_version() == "0.0.0"


def test_preflight_failure(
    isolated_deployment: ReleaseManager,
    tmp_path: Path,
) -> None:
    path, checksum = create_artifact(
        tmp_path,
        "1.0.0",
    )

    with patch(
        "app.deployment.verifier.DeploymentVerifier.verify",
        return_value=VerificationResult(
            False,
            "Baseline unhealthy",
            1,
        ),
    ):
        _, status = deploy_release(path, checksum)

    assert status == "failed"

    assert isolated_deployment.current_version() == "0.0.0"

    assert not (isolated_deployment.releases / "1.0.0").exists()


def test_rollback_verification_failure(
    isolated_deployment: ReleaseManager,
    tmp_path: Path,
) -> None:
    path, checksum = create_artifact(
        tmp_path,
        "1.0.0",
    )

    with patch(
        "app.deployment.verifier.DeploymentVerifier.verify",
        side_effect=[
            VerificationResult(True, "Preflight", 1),
            VerificationResult(False, "Unhealthy", 1),
            VerificationResult(False, "Unavailable", 1),
        ],
    ):
        _, status = deploy_release(path, checksum)

    assert status == "rollback_failed"

    assert isolated_deployment.current_version() == "0.0.0"


def test_deployment_audit(
    isolated_deployment: ReleaseManager,
    tmp_path: Path,
) -> None:
    path, checksum = create_artifact(
        tmp_path,
        "1.0.0",
    )

    with patch(
        "app.deployment.verifier.DeploymentVerifier.verify",
        return_value=VerificationResult(
            True,
            "Verified",
            1,
        ),
    ):
        deployment_id, _ = deploy_release(
            path,
            checksum,
        )

    with SessionLocal() as session:
        actions = list(
            session.scalars(
                select(AuditLog.action)
                .where(
                    AuditLog.resource_type == "deployment",
                    AuditLog.resource_id == str(deployment_id),
                )
                .order_by(AuditLog.id)
            )
        )

    assert actions == [
        "deployment.started",
        "deployment.successful",
    ]


def test_deployment_list_endpoint() -> None:
    response = client.get("/api/v1/deployments")

    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_deployment_statistics_endpoint() -> None:
    response = client.get("/api/v1/deployments/statistics")

    assert response.status_code == 200

    assert "rolled_back_deployments" in response.json()


def test_unknown_deployment() -> None:
    response = client.get("/api/v1/deployments/999999")

    assert response.status_code == 404


def test_unknown_deployment_audit() -> None:
    response = client.get("/api/v1/deployments/999999/audit")

    assert response.status_code == 404


def test_invalid_deployment_limit() -> None:
    response = client.get("/api/v1/deployments?limit=0")

    assert response.status_code == 422
