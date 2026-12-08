import json
from datetime import UTC, datetime
from pathlib import Path

from app.main import app


def read_report(path: Path) -> dict:
    if not path.is_file():
        return {}

    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    tests = read_report(Path("reports/tests/test-summary.json"))

    coverage = read_report(Path("reports/coverage/coverage.json"))

    security = read_report(Path("reports/security/bandit.json"))

    dependencies = read_report(Path("reports/security/dependency-audit.json"))

    quality = read_report(Path("reports/quality-summary.json"))

    totals = coverage.get("totals", {})

    security_results = security.get("results", [])

    vulnerable_packages = [
        item for item in dependencies.get("dependencies", []) if item.get("vulns")
    ]

    branches = totals.get("num_branches", 0)

    branch_coverage = (
        round(
            totals.get("covered_branches", 0) / branches * 100,
            2,
        )
        if branches
        else None
    )

    metrics = {
        "project": "ServiceWatch",
        "generated_at": datetime.now(UTC).isoformat(),
        "api_endpoints": sum(len(methods) for methods in app.openapi()["paths"].values()),
        "application_files": len(list(Path("app").rglob("*.py"))),
        "test_files": len(list(Path("tests").rglob("test_*.py"))),
        "documentation_files": len(list(Path("docs").rglob("*.md"))),
        "tests": tests or None,
        "coverage": {
            "combined_percent": totals.get("percent_covered"),
            "branch_percent": branch_coverage,
            "statements": totals.get("num_statements"),
            "covered_statements": totals.get("covered_lines"),
            "missing_statements": totals.get("missing_lines"),
        },
        "static_security": {
            "report_available": bool(security),
            "high": (
                sum(item["issue_severity"] == "HIGH" for item in security_results)
                if security
                else None
            ),
            "medium": (
                sum(item["issue_severity"] == "MEDIUM" for item in security_results)
                if security
                else None
            ),
            "low": (
                sum(item["issue_severity"] == "LOW" for item in security_results)
                if security
                else None
            ),
        },
        "dependency_audit": {
            "report_available": bool(dependencies),
            "vulnerable_packages": (len(vulnerable_packages) if dependencies else None),
            "known_vulnerabilities": (
                sum(len(item["vulns"]) for item in vulnerable_packages) if dependencies else None
            ),
            "skipped_packages": (
                sum(bool(item.get("skip_reason")) for item in dependencies.get("dependencies", []))
                if dependencies
                else None
            ),
        },
        "quality_gate": {
            "status": quality.get("status"),
            "passed_checks": quality.get("passed_checks"),
            "failed_checks": quality.get("failed_checks"),
            "dependency_audit_skipped": quality.get("dependency_audit_skipped"),
        },
    }

    path = Path("reports/project-metrics.json")

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    output = json.dumps(
        metrics,
        indent=2,
    )

    path.write_text(
        output + "\n",
        encoding="utf-8",
    )

    print(output)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
