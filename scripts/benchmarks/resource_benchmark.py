import argparse
import json
import statistics
from datetime import UTC, datetime
from pathlib import Path

import psutil

REPORT_PATH = Path("reports/benchmarks/resources.json")


def main() -> int:
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--pid",
        type=int,
        required=True,
    )

    parser.add_argument(
        "--duration",
        type=int,
        default=60,
    )

    args = parser.parse_args()

    if not 10 <= args.duration <= 300:
        parser.error("Duration must be between 10 and 300 seconds.")

    process = psutil.Process(args.pid)

    samples = []

    print(f"Monitoring PID {args.pid} for {args.duration} seconds.")

    for _ in range(args.duration):
        try:
            cpu = process.cpu_percent(interval=1)

            memory = process.memory_info().rss / 1024 / 1024

            sample = {
                "timestamp": datetime.now(UTC).isoformat(),
                "cpu_percent": cpu,
                "rss_memory_mb": round(memory, 3),
                "threads": process.num_threads(),
            }

            samples.append(sample)

            print(
                f"CPU={cpu:7.2f}% RSS={memory:8.2f} MB",
                flush=True,
            )

        except psutil.NoSuchProcess:
            print("Target process exited.")
            break

    if not samples:
        print("No resource samples collected.")
        return 1

    report = {
        "generated_at": datetime.now(UTC).isoformat(),
        "pid": args.pid,
        "requested_duration_seconds": args.duration,
        "samples_collected": len(samples),
        "mean_cpu_percent": round(
            statistics.mean(item["cpu_percent"] for item in samples),
            3,
        ),
        "peak_cpu_percent": max(item["cpu_percent"] for item in samples),
        "mean_rss_memory_mb": round(
            statistics.mean(item["rss_memory_mb"] for item in samples),
            3,
        ),
        "peak_rss_memory_mb": max(item["rss_memory_mb"] for item in samples),
        "samples": samples,
    }

    REPORT_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    REPORT_PATH.write_text(json.dumps(report, indent=2) + "\n")

    print(
        json.dumps(
            {key: value for key, value in report.items() if key != "samples"},
            indent=2,
        )
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
