import logging
import socket
import time
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.incidents.engine import ACTIVE_INCIDENT_STATES
from app.models import Host, Incident, RecoveryAttempt, Service
from app.monitoring.network import NetworkMonitor
from app.monitoring.service import ServiceMonitor
from app.recovery.executor import ExecutionResult, RecoveryExecutor
from app.recovery.policy import evaluate_recovery_policy
from app.schemas.recovery import RecoveryStatistics
from app.services.incident_service import write_incident_audit
from app.services.network_service import inspect_service_health

logger = logging.getLogger("servicewatch.recovery")


@dataclass(frozen=True)
class RecoveryReservation:
    attempt_id: int
    incident_id: int
    service_id: int
    unit_name: str
    previous_status: str


def reserve_recovery(
    incident_id: int,
) -> RecoveryReservation | None:
    settings = get_settings()

    with SessionLocal.begin() as session:
        service_id = session.scalar(select(Incident.service_id).where(Incident.id == incident_id))

        if service_id is None:
            return None

        service = session.scalar(select(Service).where(Service.id == service_id).with_for_update())

        if service is None:
            return None

        host = session.get(Host, service.host_id)

        if host is None or not host.enabled or host.hostname != socket.gethostname():
            return None

        incident = session.scalar(
            select(Incident).where(Incident.id == incident_id).with_for_update()
        )

        if incident is None or incident.status not in ACTIVE_INCIDENT_STATES:
            return None

        attempts = list(
            session.scalars(
                select(RecoveryAttempt)
                .where(RecoveryAttempt.incident_id == incident.id)
                .order_by(RecoveryAttempt.attempt_number.desc())
            )
        )

        last_attempt = attempts[0] if attempts else None

        decision = evaluate_recovery_policy(
            globally_enabled=settings.recovery_enabled,
            service_enabled=service.enabled,
            auto_recover=service.auto_recover,
            unit_name=service.unit_name,
            service_status=service.status,
            attempt_count=len(attempts),
            max_attempts=settings.recovery_max_attempts,
            cooldown_seconds=(settings.recovery_cooldown_seconds),
            last_attempt_at=(
                last_attempt.finished_at or last_attempt.started_at
                if last_attempt is not None
                else None
            ),
            attempt_in_progress=any(
                attempt.status in {"pending", "running"} for attempt in attempts
            ),
            now=datetime.now(UTC),
        )

        if not decision.allowed:
            logger.debug(
                "Recovery skipped for incident %s: %s",
                incident.id,
                decision.reason,
            )
            return None

        previous_status = incident.status

        attempt = RecoveryAttempt(
            incident_id=incident.id,
            attempt_number=(last_attempt.attempt_number + 1 if last_attempt is not None else 1),
            action="systemd_restart",
            status="running",
            started_at=datetime.now(UTC),
        )

        session.add(attempt)
        incident.status = "recovering"
        session.flush()

        write_incident_audit(
            session,
            incident,
            "recovery.started",
            "recovery-worker",
            {
                "attempt_id": attempt.id,
                "attempt_number": attempt.attempt_number,
                "unit_name": service.unit_name,
            },
        )

        return RecoveryReservation(
            attempt_id=attempt.id,
            incident_id=incident.id,
            service_id=service.id,
            unit_name=service.unit_name,
            previous_status=previous_status,
        )


def verify_service(
    service_id: int,
) -> tuple[bool, str]:
    settings = get_settings()
    timeout = settings.check_timeout_seconds

    for attempt in range(3):
        with SessionLocal() as session:
            service = session.get(Service, service_id)

            if service is None:
                return False, "Service no longer registered"

            result = inspect_service_health(
                service,
                ServiceMonitor(timeout),
                NetworkMonitor(timeout),
            )

            if result.overall_status == "healthy":
                return True, "Post-restart health verified"

            status = result.overall_status

        if attempt < 2:
            time.sleep(2)

    return False, f"Post-restart health remains {status}"


def finish_recovery(
    reservation: RecoveryReservation,
    execution: ExecutionResult,
    verified: bool,
    verification_message: str,
) -> None:
    with SessionLocal.begin() as session:
        session.execute(
            select(Service.id).where(Service.id == reservation.service_id).with_for_update()
        ).scalar_one()

        incident = session.scalar(
            select(Incident).where(Incident.id == reservation.incident_id).with_for_update()
        )

        attempt = session.get(
            RecoveryAttempt,
            reservation.attempt_id,
        )

        if incident is None or attempt is None:
            raise RuntimeError("Recovery reservation no longer exists")

        if attempt.status != "running":
            raise RuntimeError("Recovery attempt is not running")

        successful = execution.success and verified

        attempt.status = "successful" if successful else "failed"

        attempt.exit_code = execution.exit_code
        attempt.output = (f"{execution.output}\n{verification_message}").strip()[:4000]

        attempt.error = None if successful else (execution.error or verification_message)[:4000]

        attempt.finished_at = datetime.now(UTC)

        if incident.status == "recovering":
            incident.status = "acknowledged" if incident.acknowledged_at is not None else "open"

        write_incident_audit(
            session,
            incident,
            ("recovery.succeeded" if successful else "recovery.failed"),
            "recovery-worker",
            {
                "attempt_id": attempt.id,
                "attempt_number": attempt.attempt_number,
                "exit_code": execution.exit_code,
                "verified": verified,
                "verification_message": verification_message,
            },
        )


def recover_incident(
    incident_id: int,
) -> bool:
    reservation = reserve_recovery(incident_id)

    if reservation is None:
        return False

    logger.warning(
        "Starting recovery attempt %s for %s",
        reservation.attempt_id,
        reservation.unit_name,
    )

    execution = ExecutionResult(
        success=False,
        exit_code=None,
        output="",
        error="Recovery did not complete",
    )

    verified = False
    verification_message = "Verification not performed"

    try:
        execution = RecoveryExecutor().restart_service(reservation.unit_name)

        if execution.success:
            verified, verification_message = verify_service(reservation.service_id)

    except Exception as exc:
        logger.exception("Recovery execution failed")
        verification_message = str(exc)[:1000]

    finally:
        finish_recovery(
            reservation,
            execution,
            verified,
            verification_message,
        )

    logger.info(
        "Recovery attempt %s completed | Command=%s | Verified=%s",
        reservation.attempt_id,
        execution.success,
        verified,
    )

    return execution.success and verified


def run_recovery_cycle() -> int:
    if not get_settings().recovery_enabled:
        return 0

    with SessionLocal() as session:
        incident_ids = list(
            session.scalars(
                select(Incident.id)
                .where(Incident.status.in_(ACTIVE_INCIDENT_STATES))
                .order_by(Incident.detected_at)
            )
        )

    successful = 0

    for incident_id in incident_ids:
        try:
            if recover_incident(incident_id):
                successful += 1

        except Exception:
            logger.exception(
                "Recovery cycle failed for incident %s",
                incident_id,
            )

    return successful


def get_recovery_statistics() -> RecoveryStatistics:
    with SessionLocal() as session:
        attempts = list(session.scalars(select(RecoveryAttempt)))

        successful = sum(attempt.status == "successful" for attempt in attempts)

        failed = sum(attempt.status == "failed" for attempt in attempts)

        durations = [
            max(
                0.0,
                (attempt.finished_at - attempt.started_at).total_seconds(),
            )
            for attempt in attempts
            if attempt.finished_at is not None
        ]

        completed = successful + failed

        return RecoveryStatistics(
            total_attempts=len(attempts),
            successful_attempts=successful,
            failed_attempts=failed,
            running_attempts=sum(attempt.status == "running" for attempt in attempts),
            pending_attempts=sum(attempt.status == "pending" for attempt in attempts),
            success_rate_percent=(round(successful / completed * 100, 2) if completed else None),
            average_duration_seconds=(
                round(sum(durations) / len(durations), 2) if durations else None
            ),
        )
