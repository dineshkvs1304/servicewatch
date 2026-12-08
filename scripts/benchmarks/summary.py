import json
from datetime import UTC, datetime
from pathlib import Path

REPORT_DIRECTORY = Path("reports/benchmarks")


def load_report(filename: str) -> dict:
    path = REPORT_DIRECTORY / filename

    if not path.is_file():
        return {}

    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    recovery = load_report("recovery.json")
    deployment = load_report("deployment.json")
    api = load_report("api.json")
    resources = load_report("resources.json")
    environment = load_report("environment.json")

    scenarios = api.get("scenarios", [])

    protected = [
        item for item in scenarios if item["endpoint"].startswith("/api/") and item["failed"] == 0
    ]

    public = [item for item in scenarios if item["endpoint"] == "/health" and item["failed"] == 0]

    best_protected = max(
        protected,
        key=lambda item: item["successful_requests_per_second"],
        default=None,
    )

    best_public = max(
        public,
        key=lambda item: item["successful_requests_per_second"],
        default=None,
    )

    report = {
        "project": "ServiceWatch",
        "generated_at": datetime.now(UTC).isoformat(),
        "environment": environment or None,
        "recovery": {
            "completed_trials": recovery.get("completed_trials"),
            "successful_trials": recovery.get("successful_trials"),
            "success_rate_percent": recovery.get("success_rate_percent"),
            "mean_detection_seconds": recovery.get("mean_detection_seconds"),
            "mean_restoration_seconds": recovery.get("mean_restoration_seconds"),
            "mean_resolution_seconds": recovery.get("mean_resolution_seconds"),
        },
        "deployment": {
            "healthy_deployment_verified": deployment.get("healthy_deployment_verified"),
            "previous_version_restored": deployment.get("previous_version_restored"),
            "deployment_duration_seconds": deployment.get("healthy_deployment", {}).get(
                "duration_seconds"
            ),
            "failed_deployment_and_rollback_seconds": (
                deployment.get("unhealthy_deployment", {}).get("duration_seconds")
            ),
        },
        "api": {
            "total_requests": api.get("total_requests"),
            "total_successful": api.get("total_successful"),
            "total_failed": api.get("total_failed"),
            "error_rate_percent": api.get("error_rate_percent"),
            "scenario_count": api.get("scenario_count"),
            "best_public_health_scenario": best_public,
            "best_authenticated_scenario": best_protected,
        },
        "resources": {
            "samples_collected": resources.get("samples_collected"),
            "mean_cpu_percent": resources.get("mean_cpu_percent"),
            "peak_cpu_percent": resources.get("peak_cpu_percent"),
            "mean_rss_memory_mb": resources.get("mean_rss_memory_mb"),
            "peak_rss_memory_mb": resources.get("peak_rss_memory_mb"),
        },
        "reports_available": {
            "recovery": bool(recovery),
            "deployment": bool(deployment),
            "api": bool(api),
            "resources": bool(resources),
            "environment": bool(environment),
        },
    }

    output = REPORT_DIRECTORY / "summary.json"

    output.write_text(json.dumps(report, indent=2) + "\n")

    print(json.dumps(report, indent=2))

    return 0 if all(report["reports_available"].values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
