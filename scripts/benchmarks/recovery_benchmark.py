import argparse
import json
import socket
import statistics
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import func, select

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.models import Host, Incident, RecoveryAttempt, Service

REPORT_PATH = Path("reports/benchmarks/recovery.json")

UNIT_NAME = "nginx.service"

ACTIVE_STATES = (
    "open",
    "acknowledged",
    "recovering",
)


def service_is_active() -> bool:
    result = subprocess.run(
        [
            "/usr/bin/systemctl",
            "is-active",
            "--quiet",
            UNIT_NAME,
        ],
        capture_output=True,
        check=False,
        timeout=10,
    )

    return result.returncode == 0


def restore_service() -> None:
    subprocess.run(
        [
            "/usr/bin/sudo",
            "-n",
            "/usr/bin/systemctl",
            "restart",
            UNIT_NAME,
        ],
        check=True,
        timeout=30,
    )


def stop_service() -> None:
    subprocess.run(
        [
            "/usr/bin/sudo",
            "-n",
            "/usr/bin/systemctl",
            "stop",
            UNIT_NAME,
        ],
        check=True,
        timeout=30,
    )


def find_service() -> int:
    with SessionLocal() as session:
        service = session.scalar(
            select(Service)
            .join(Host, Service.host_id == Host.id)
            .where(
                Host.hostname == socket.gethostname(),
                Host.enabled.is_(True),
                Service.unit_name == UNIT_NAME,
                Service.enabled.is_(True),
                Service.auto_recover.is_(True),
            )
        )

        if service is None:
            raise RuntimeError("No eligible local Nginx service found.")

        return service.id


def ensure_clean_state(service_id: int) -> None:
    if not service_is_active():
        raise RuntimeError("Nginx must be active before a benchmark.")

    with SessionLocal() as session:
        incident = session.scalar(
            select(Incident).where(
                Incident.service_id == service_id,
                Incident.status.in_(ACTIVE_STATES),
            )
        )

        if incident is not None:
            raise RuntimeError("Resolve existing Nginx incidents before benchmarking.")


def run_trial(
    service_id: int,
    trial: int,
    timeout: int,
) -> dict:
    ensure_clean_state(service_id)

    with SessionLocal() as session:
        previous_id = session.scalar(select(func.max(Incident.id))) or 0

    print(f"\n=== RECOVERY TRIAL {trial} ===", flush=True)

    started = time.monotonic()
    started_at = datetime.now(UTC)

    detection = None
    restoration = None
    resolution = None
    incident_id = None
    recovery_attempts = []

    try:
        stop_service()

        print("Controlled outage initiated.", flush=True)

        while time.monotonic() - started < timeout:
            elapsed = time.monotonic() - started

            with SessionLocal() as session:
                incident = session.scalar(
                    select(Incident)
                    .where(
                        Incident.service_id == service_id,
                        Incident.id > previous_id,
                    )
                    .order_by(Incident.id.desc())
                    .limit(1)
                )

                if incident is not None:
                    incident_id = incident.id

                    if detection is None:
                        detection = round(elapsed, 3)

                        print(
                            f"Incident detected: {detection:.3f}s",
                            flush=True,
                        )

                    attempts = session.scalars(
                        select(RecoveryAttempt)
                        .where(RecoveryAttempt.incident_id == incident.id)
                        .order_by(RecoveryAttempt.attempt_number)
                    )

                    recovery_attempts = [
                        {
                            "attempt_number": item.attempt_number,
                            "status": item.status,
                            "exit_code": item.exit_code,
                        }
                        for item in attempts
                    ]

                    if incident.status == "resolved":
                        resolution = round(elapsed, 3)

            if restoration is None and service_is_active():
                restoration = round(
                    time.monotonic() - started,
                    3,
                )

                print(
                    f"Service active: {restoration:.3f}s",
                    flush=True,
                )

            if resolution is not None and restoration is not None:
                break

            time.sleep(1)

        success = (
            detection is not None
            and restoration is not None
            and resolution is not None
            and any(item["status"] == "successful" for item in recovery_attempts)
        )

        result = {
            "trial": trial,
            "started_at": started_at.isoformat(),
            "incident_id": incident_id,
            "detection_seconds": detection,
            "restoration_seconds": restoration,
            "resolution_seconds": resolution,
            "recovery_attempts": recovery_attempts,
            "success": success,
        }

        print(json.dumps(result, indent=2))

        return result

    finally:
        if not service_is_active():
            print(
                "Safety cleanup: restoring Nginx.",
                flush=True,
            )

            restore_service()


def main() -> int:
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--trials",
        type=int,
        default=3,
    )

    parser.add_argument(
        "--timeout",
        type=int,
        default=180,
    )

    parser.add_argument(
        "--confirm-local-outage",
        action="store_true",
    )

    args = parser.parse_args()

    if not args.confirm_local_outage:
        parser.error("Explicit local outage confirmation is required.")

    if not 1 <= args.trials <= 5:
        parser.error("Trials must be between 1 and 5.")

    if not 60 <= args.timeout <= 300:
        parser.error("Timeout must be between 60 and 300.")

    settings = get_settings()

    if settings.app_env != "development":
        raise RuntimeError("Benchmark requires the development environment.")

    if not settings.recovery_enabled:
        raise RuntimeError("Recovery must be enabled for this benchmark.")

    service_id = find_service()

    results = []

    REPORT_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    for trial in range(1, args.trials + 1):
        result = run_trial(
            service_id,
            trial,
            args.timeout,
        )

        results.append(result)

        REPORT_PATH.write_text(
            json.dumps(
                {"trials": results},
                indent=2,
            )
            + "\n"
        )

        if not result["success"]:
            print("Trial failed. Remaining trials cancelled.")
            break

        if trial < args.trials:
            time.sleep(settings.recovery_cooldown_seconds + 15)

    successful = [item for item in results if item["success"]]

    summary = {
        "generated_at": datetime.now(UTC).isoformat(),
        "requested_trials": args.trials,
        "completed_trials": len(results),
        "successful_trials": len(successful),
        "success_rate_percent": round(
            len(successful) / len(results) * 100,
            2,
        ),
        "mean_detection_seconds": (
            round(
                statistics.mean(item["detection_seconds"] for item in successful),
                3,
            )
            if successful
            else None
        ),
        "mean_restoration_seconds": (
            round(
                statistics.mean(item["restoration_seconds"] for item in successful),
                3,
            )
            if successful
            else None
        ),
        "mean_resolution_seconds": (
            round(
                statistics.mean(item["resolution_seconds"] for item in successful),
                3,
            )
            if successful
            else None
        ),
        "trials": results,
    }

    REPORT_PATH.write_text(json.dumps(summary, indent=2) + "\n")

    print("\n=== RECOVERY BENCHMARK SUMMARY ===")
    print(json.dumps(summary, indent=2))

    return 0 if len(successful) == args.trials else 1


if __name__ == "__main__":
    raise SystemExit(main())
