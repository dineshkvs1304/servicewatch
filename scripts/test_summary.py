import argparse
import json
from pathlib import Path

from defusedxml import ElementTree as ET


def main() -> int:
    parser = argparse.ArgumentParser(description="Summarize automated test results.")

    parser.add_argument(
        "--report",
        type=Path,
        default=Path("reports/tests/junit.xml"),
    )

    args = parser.parse_args()

    if not args.report.is_file():
        print("JUnit test report not found.")
        return 1

    # This report is generated locally by pytest.
    root = ET.parse(args.report).getroot()

    suites = [root] if root.tag == "testsuite" else root.findall("testsuite")

    totals = {
        "tests": 0,
        "failures": 0,
        "errors": 0,
        "skipped": 0,
        "duration_seconds": 0.0,
    }

    for suite in suites:
        for key in (
            "tests",
            "failures",
            "errors",
            "skipped",
        ):
            totals[key] += int(suite.attrib.get(key, "0"))

        totals["duration_seconds"] += float(suite.attrib.get("time", "0"))

    passed = totals["tests"] - totals["failures"] - totals["errors"] - totals["skipped"]

    result = {
        **totals,
        "passed": passed,
        "duration_seconds": round(
            totals["duration_seconds"],
            2,
        ),
    }

    result["pass_rate"] = (
        round(
            passed / totals["tests"] * 100,
            2,
        )
        if totals["tests"]
        else 0.0
    )

    output = Path("reports/tests/test-summary.json")

    output.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    output.write_text(json.dumps(result, indent=2) + "\n")

    print("=" * 60)
    print("SERVICEWATCH TEST SUMMARY")
    print("=" * 60)

    for key, value in result.items():
        print(f"{key.replace('_', ' ').title()}: {value}")

    print(f"\nReport: {output}")

    return 0 if (totals["tests"] > 0 and totals["failures"] == 0 and totals["errors"] == 0) else 1


if __name__ == "__main__":
    raise SystemExit(main())
