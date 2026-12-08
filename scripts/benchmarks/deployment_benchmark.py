import argparse
import hashlib
import json
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import httpx

REPORT_PATH = Path("reports/benchmarks/deployment.json")

HEALTH_URL = "http://127.0.0.1:8081/health.json"


def get_health() -> dict:
    response = httpx.get(
        HEALTH_URL,
        timeout=5,
        trust_env=False,
    )

    response.raise_for_status()

    return response.json()


def deploy(
    artifact: Path,
    service_id: int,
) -> dict:
    with artifact.open("rb") as stream:
        checksum = hashlib.file_digest(
            stream,
            "sha256",
        ).hexdigest()

    started = time.perf_counter()

    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "scripts.deploy_release",
            "--service-id",
            str(service_id),
            "--artifact",
            str(artifact),
            "--checksum",
            checksum,
        ],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )

    elapsed = round(
        time.perf_counter() - started,
        3,
    )

    return {
        "artifact": artifact.name,
        "duration_seconds": elapsed,
        "exit_code": result.returncode,
        "stdout": result.stdout,
        "stderr": result.stderr,
        "health_after_deployment": get_health(),
    }


def main() -> int:
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--service-id",
        type=int,
        required=True,
    )

    parser.add_argument(
        "--healthy-version",
        default="2.0.0",
    )

    parser.add_argument(
        "--unhealthy-version",
        default="2.1.0",
    )

    args = parser.parse_args()

    before = get_health()

    if before.get("status") != "healthy":
        raise RuntimeError("Deployment target must initially be healthy.")

    healthy_artifact = Path(f"artifacts/release-{args.healthy_version}.json")

    unhealthy_artifact = Path(f"artifacts/release-{args.unhealthy_version}.json")

    if not (healthy_artifact.is_file() and unhealthy_artifact.is_file()):
        raise RuntimeError("Release artifacts not found.")

    healthy = deploy(
        healthy_artifact,
        args.service_id,
    )

    healthy_success = (
        healthy["exit_code"] == 0
        and healthy["health_after_deployment"].get("version") == args.healthy_version
        and healthy["health_after_deployment"].get("status") == "healthy"
    )

    if not healthy_success:
        print(json.dumps(healthy, indent=2))
        raise RuntimeError("Healthy deployment did not succeed.")

    unhealthy = deploy(
        unhealthy_artifact,
        args.service_id,
    )

    rollback_success = (
        unhealthy["health_after_deployment"].get("version") == args.healthy_version
        and unhealthy["health_after_deployment"].get("status") == "healthy"
    )

    report = {
        "generated_at": datetime.now(UTC).isoformat(),
        "initial_health": before,
        "healthy_deployment": healthy,
        "healthy_deployment_verified": healthy_success,
        "unhealthy_deployment": unhealthy,
        "previous_version_restored": rollback_success,
    }

    REPORT_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    REPORT_PATH.write_text(json.dumps(report, indent=2) + "\n")

    print(json.dumps(report, indent=2))

    return 0 if rollback_success else 1


if __name__ == "__main__":
    raise SystemExit(main())
