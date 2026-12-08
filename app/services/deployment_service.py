import socket
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select

from app.db.session import SessionLocal
from app.deployment.artifacts import load_artifact
from app.deployment.releases import (
    ReleaseError,
    ReleaseManager,
)
from app.deployment.settings import (
    get_deployment_settings,
)
from app.deployment.verifier import DeploymentVerifier
from app.models import AuditLog, Deployment, Host, Service
from app.schemas.deployments import DeploymentStatistics


def create_verifier() -> DeploymentVerifier:
    settings = get_deployment_settings()

    return DeploymentVerifier(
        url=settings.health_url,
        timeout=settings.timeout_seconds,
        attempts=settings.verification_attempts,
        interval=settings.verification_interval_seconds,
    )


def start_deployment(
    version: str,
    previous_version: str,
    artifact_path: str,
    checksum: str,
) -> int:
    with SessionLocal.begin() as session:
        service = session.scalar(
            select(Service)
            .join(Host, Host.id == Service.host_id)
            .where(
                Service.name == "Deployment Demo",
                Host.hostname == socket.gethostname(),
            )
        )

        if service is None:
            raise ReleaseError("Deployment target is not registered")

        deployment = Deployment(
            service_id=service.id,
            version=version,
            previous_version=previous_version,
            status="running",
            artifact_path=artifact_path,
            checksum=checksum,
            started_at=datetime.now(UTC),
        )

        session.add(deployment)
        session.flush()

        session.add(
            AuditLog(
                actor="deployment-worker",
                action="deployment.started",
                resource_type="deployment",
                resource_id=str(deployment.id),
                outcome="success",
                details={
                    "version": version,
                    "previous_version": previous_version,
                },
            )
        )

        return deployment.id


def finish_deployment(
    deployment_id: int,
    status: str,
    message: str,
) -> None:
    with SessionLocal.begin() as session:
        deployment = session.get(
            Deployment,
            deployment_id,
        )

        if deployment is None:
            raise ReleaseError("Deployment record not found")

        deployment.status = status
        deployment.output = message[:4000]
        deployment.finished_at = datetime.now(UTC)

        session.add(
            AuditLog(
                actor="deployment-worker",
                action=f"deployment.{status}",
                resource_type="deployment",
                resource_id=str(deployment_id),
                outcome=("success" if status == "successful" else "failure"),
                details={
                    "version": deployment.version,
                    "previous_version": (deployment.previous_version),
                    "message": message[:1000],
                },
            )
        )


def deploy_release(
    artifact_path: Path,
    expected_checksum: str,
) -> tuple[int, str]:
    artifact = load_artifact(
        artifact_path,
        expected_checksum,
    )

    settings = get_deployment_settings()

    manager = ReleaseManager(settings.root)
    verifier = create_verifier()

    with manager.lock():
        previous_version = manager.current_version()

        if previous_version is None:
            raise ReleaseError("No baseline release available")

        if artifact.version == previous_version:
            raise ReleaseError("Requested version is already active")

        deployment_id = start_deployment(
            version=artifact.version,
            previous_version=previous_version,
            artifact_path=str(artifact_path),
            checksum=artifact.checksum,
        )

        status = "failed"
        message = "Deployment did not complete"
        activated = False

        try:
            preflight = verifier.verify(previous_version)

            if not preflight.success:
                raise ReleaseError("Pre-deployment health check failed: " + preflight.message)

            manager.stage(artifact)
            manager.activate(artifact.version)
            activated = True

            result = verifier.verify(artifact.version)

            if not result.success:
                raise ReleaseError("Post-deployment verification failed: " + result.message)

            status = "successful"
            message = result.message

        except Exception as exc:
            message = str(exc)

            if activated:
                try:
                    manager.rollback(previous_version)

                    rollback_result = verifier.verify(previous_version)

                    if rollback_result.success:
                        status = "rolled_back"
                        message += f"; restored {previous_version}"
                    else:
                        status = "rollback_failed"
                        message += "; rollback verification failed: " + rollback_result.message

                except Exception as rollback_error:
                    status = "rollback_failed"
                    message += "; rollback failed: " + str(rollback_error)

        finally:
            finish_deployment(
                deployment_id,
                status,
                message,
            )

        return deployment_id, status


def get_deployment_statistics() -> DeploymentStatistics:
    with SessionLocal() as session:
        deployments = list(session.scalars(select(Deployment)))

        successful = sum(item.status == "successful" for item in deployments)

        failed = sum(item.status == "failed" for item in deployments)

        rolled_back = sum(item.status == "rolled_back" for item in deployments)

        rollback_failed = sum(item.status == "rollback_failed" for item in deployments)

        running = sum(item.status == "running" for item in deployments)

        durations = [
            max(
                0.0,
                (item.finished_at - item.started_at).total_seconds(),
            )
            for item in deployments
            if item.finished_at is not None
        ]

        completed = successful + failed + rolled_back + rollback_failed

        return DeploymentStatistics(
            total_deployments=len(deployments),
            successful_deployments=successful,
            failed_deployments=failed,
            rolled_back_deployments=rolled_back,
            rollback_failed_deployments=rollback_failed,
            running_deployments=running,
            success_rate_percent=(round(successful / completed * 100, 2) if completed else None),
            average_duration_seconds=(
                round(sum(durations) / len(durations), 2) if durations else None
            ),
        )
