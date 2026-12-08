import argparse
import json
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
REPORT_DIRECTORY = PROJECT_ROOT / "reports"


@dataclass(frozen=True)
class CheckResult:
    name: str
    status: str
    exit_code: int
    duration_seconds: float


def run_check(
    name: str,
    arguments: list[str],
) -> CheckResult:
    print()
    print("=" * 72, flush=True)
    print(name, flush=True)
    print("=" * 72, flush=True)

    started = time.perf_counter()

    completed = subprocess.run(
        [sys.executable, *arguments],
        cwd=PROJECT_ROOT,
        check=False,
    )

    duration = round(
        time.perf_counter() - started,
        2,
    )

    status = "passed" if completed.returncode == 0 else "failed"

    print(
        f"{name}: {status.upper()} ({duration:.2f}s)",
        flush=True,
    )

    return CheckResult(
        name=name,
        status=status,
        exit_code=completed.returncode,
        duration_seconds=duration,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Run ServiceWatch quality checks.")

    parser.add_argument(
        "--coverage-threshold",
        type=float,
        default=85.0,
    )

    parser.add_argument(
        "--skip-dependency-audit",
        action="store_true",
        help="Skip the network-dependent vulnerability audit.",
    )

    args = parser.parse_args()

    if not 0 <= args.coverage_threshold <= 100:
        parser.error("Coverage threshold must be between 0 and 100")

    for directory in (
        "coverage",
        "security",
        "tests",
    ):
        (REPORT_DIRECTORY / directory).mkdir(
            parents=True,
            exist_ok=True,
        )

    checks: list[tuple[str, list[str]]] = [
        (
            "Dependency consistency",
            ["-m", "pip", "check"],
        ),
        (
            "Ruff linting",
            ["-m", "ruff", "check", "."],
        ),
        (
            "Ruff formatting",
            ["-m", "ruff", "format", "--check", "."],
        ),
        (
            "Static type checking",
            ["-m", "mypy", "app"],
        ),
        (
            "Regression tests and coverage",
            [
                "-m",
                "pytest",
                "--cov=app",
                "--cov-branch",
                "--cov-report=term-missing",
                "--cov-report=json:reports/coverage/coverage.json",
                "--cov-report=xml:reports/coverage/coverage.xml",
                "--cov-report=html:reports/coverage/html",
                f"--cov-fail-under={args.coverage_threshold}",
                "--junitxml=reports/tests/junit.xml",
                "-q",
            ],
        ),
        (
            "Static security analysis",
            [
                "-m",
                "bandit",
                "-r",
                "app",
                "scripts",
                "-ll",
                "-f",
                "json",
                "-o",
                "reports/security/bandit-gate.json",
            ],
        ),
    ]

    if not args.skip_dependency_audit:
        checks.append(
            (
                "Dependency vulnerability audit",
                [
                    "-m",
                    "pip_audit",
                    "--format",
                    "json",
                    "--output",
                    "reports/security/dependency-audit.json",
                ],
            )
        )

    started = time.perf_counter()

    results = [run_check(name, arguments) for name, arguments in checks]

    passed = sum(result.status == "passed" for result in results)

    failed = len(results) - passed

    duration = round(
        time.perf_counter() - started,
        2,
    )

    summary = {
        "generated_at": datetime.now(UTC).isoformat(),
        "status": "passed" if failed == 0 else "failed",
        "coverage_threshold": args.coverage_threshold,
        "dependency_audit_skipped": args.skip_dependency_audit,
        "total_checks": len(results),
        "passed_checks": passed,
        "failed_checks": failed,
        "duration_seconds": duration,
        "checks": [asdict(result) for result in results],
    }

    report_path = REPORT_DIRECTORY / "quality-summary.json"

    report_path.write_text(
        json.dumps(summary, indent=2) + "\n",
        encoding="utf-8",
    )

    print()
    print("=" * 72)
    print("SERVICEWATCH QUALITY GATE")
    print("=" * 72)

    for result in results:
        print(f"{result.status.upper():7s} | {result.name} | {result.duration_seconds:.2f}s")

    print()
    print(f"Passed: {passed}/{len(results)}")
    print(f"Failed: {failed}")
    print(f"Total duration: {duration:.2f}s")
    print(f"Report: {report_path}")

    if args.skip_dependency_audit:
        print("Dependency vulnerability audit: SKIPPED")

    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
