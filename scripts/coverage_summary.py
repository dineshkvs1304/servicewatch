import argparse
import json
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description="Summarize ServiceWatch test coverage.")

    parser.add_argument(
        "--report",
        type=Path,
        default=Path("reports/coverage/coverage.json"),
    )

    parser.add_argument(
        "--threshold",
        type=float,
        default=85.0,
    )

    parser.add_argument(
        "--limit",
        type=int,
        default=15,
    )

    args = parser.parse_args()

    if not 0 <= args.threshold <= 100:
        parser.error("Threshold must be between 0 and 100")

    if args.limit < 1:
        parser.error("Limit must be at least 1")

    if not args.report.is_file():
        print(f"Coverage report not found: {args.report}")
        return 1

    report = json.loads(args.report.read_text(encoding="utf-8"))

    totals = report["totals"]

    print("=" * 72)
    print("SERVICEWATCH COVERAGE SUMMARY")
    print("=" * 72)

    print(f"Overall coverage: {totals['percent_covered']:.2f}%")

    print(f"Executable statements: {totals['num_statements']}")

    print(f"Covered statements: {totals['covered_lines']}")

    print(f"Missing statements: {totals['missing_lines']}")

    branches = totals.get("num_branches", 0)
    covered_branches = totals.get("covered_branches", 0)

    if branches:
        branch_coverage = covered_branches / branches * 100

        print(f"Branch coverage: {branch_coverage:.2f}%")

        print(f"Covered branches: {covered_branches}/{branches}")

    modules = []

    for filename, data in report["files"].items():
        summary = data["summary"]

        if not summary["num_statements"]:
            continue

        modules.append(
            (
                filename,
                summary["percent_covered"],
                summary["missing_lines"],
            )
        )

    modules.sort(
        key=lambda item: (
            item[1],
            -item[2],
            item[0],
        )
    )

    print()
    print("LOWEST COVERAGE MODULES")
    print("-" * 72)

    for filename, coverage, missing in modules[: args.limit]:
        print(f"{coverage:6.2f}% | {missing:4d} missing | {filename}")

    print()
    print("QUALITY TARGET")
    print("-" * 72)

    print(f"Target: {args.threshold:.2f}%")

    passed = totals["percent_covered"] >= args.threshold

    print(
        "Status:",
        "PASSED" if passed else "BELOW TARGET",
    )

    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
