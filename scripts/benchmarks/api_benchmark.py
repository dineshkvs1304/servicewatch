import argparse
import asyncio
import getpass
import json
import math
import statistics
import time
from datetime import UTC, datetime
from pathlib import Path

import httpx

REPORT_PATH = Path("reports/benchmarks/api.json")

ENDPOINTS = (
    "/health",
    "/ready",
    "/api/v1/services",
    "/api/v1/operations/overview",
    "/api/v1/incidents?limit=20",
    "/api/v1/operations/timeline?limit=20",
)


def percentile(
    values: list[float],
    percentage: float,
) -> float:
    ordered = sorted(values)

    index = max(
        0,
        math.ceil(percentage / 100 * len(ordered)) - 1,
    )

    return round(ordered[index], 3)


async def request_once(
    client: httpx.AsyncClient,
    endpoint: str,
    semaphore: asyncio.Semaphore,
) -> dict:
    async with semaphore:
        started = time.perf_counter()

        try:
            response = await client.get(endpoint)

            return {
                "success": response.status_code == 200,
                "status_code": response.status_code,
                "latency_ms": (time.perf_counter() - started) * 1000,
                "error": None,
            }

        except httpx.HTTPError as exc:
            return {
                "success": False,
                "status_code": None,
                "latency_ms": (time.perf_counter() - started) * 1000,
                "error": type(exc).__name__,
            }


async def benchmark(
    client: httpx.AsyncClient,
    endpoint: str,
    requests: int,
    concurrency: int,
) -> dict:
    semaphore = asyncio.Semaphore(concurrency)

    started = time.perf_counter()

    results = await asyncio.gather(
        *[
            request_once(
                client,
                endpoint,
                semaphore,
            )
            for _ in range(requests)
        ]
    )

    elapsed = time.perf_counter() - started

    successful = [item for item in results if item["success"]]

    latencies = [item["latency_ms"] for item in successful]

    status_counts: dict[str, int] = {}

    for item in results:
        key = str(item["status_code"] or item["error"])

        status_counts[key] = status_counts.get(key, 0) + 1

    return {
        "endpoint": endpoint,
        "requests": requests,
        "concurrency": concurrency,
        "successful": len(successful),
        "failed": requests - len(successful),
        "error_rate_percent": round(
            (requests - len(successful)) / requests * 100,
            3,
        ),
        "duration_seconds": round(elapsed, 3),
        "requests_per_second": round(
            requests / elapsed,
            3,
        ),
        "successful_requests_per_second": round(
            len(successful) / elapsed,
            3,
        ),
        "mean_latency_ms": (round(statistics.mean(latencies), 3) if latencies else None),
        "p50_latency_ms": (percentile(latencies, 50) if latencies else None),
        "p95_latency_ms": (percentile(latencies, 95) if latencies else None),
        "p99_latency_ms": (percentile(latencies, 99) if latencies else None),
        "max_latency_ms": (round(max(latencies), 3) if latencies else None),
        "status_counts": status_counts,
    }


async def run(
    username: str,
    password: str,
    requests: int,
) -> int:
    scenarios = []

    async with httpx.AsyncClient(
        base_url="http://127.0.0.1:8000",
        auth=(username, password),
        timeout=30,
        trust_env=False,
        limits=httpx.Limits(
            max_connections=20,
            max_keepalive_connections=20,
        ),
    ) as client:
        response = await client.get("/api/v1/services")

        response.raise_for_status()

        for endpoint in ENDPOINTS:
            for _ in range(10):
                warmup = await client.get(endpoint)
                warmup.raise_for_status()

            for concurrency in (1, 5, 10, 20):
                result = await benchmark(
                    client,
                    endpoint,
                    requests,
                    concurrency,
                )

                scenarios.append(result)

                print(
                    f"{endpoint:40s} "
                    f"c={concurrency:2d} "
                    f"rps={result['requests_per_second']:8.2f} "
                    f"p95={result['p95_latency_ms']}ms "
                    f"errors={result['failed']}",
                    flush=True,
                )

                await asyncio.sleep(1)

    total_requests = sum(item["requests"] for item in scenarios)

    total_failed = sum(item["failed"] for item in scenarios)

    report = {
        "generated_at": datetime.now(UTC).isoformat(),
        "environment": {
            "base_url": "http://127.0.0.1:8000",
            "authentication": "HTTP Basic",
            "server_workers": 1,
            "concurrency_levels": [1, 5, 10, 20],
        },
        "total_requests": total_requests,
        "total_successful": (total_requests - total_failed),
        "total_failed": total_failed,
        "error_rate_percent": round(
            total_failed / total_requests * 100,
            3,
        ),
        "scenario_count": len(scenarios),
        "scenarios": scenarios,
    }

    REPORT_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    REPORT_PATH.write_text(json.dumps(report, indent=2) + "\n")

    print("\n=== API BENCHMARK SUMMARY ===")
    print("Requests:", total_requests)
    print("Successful:", total_requests - total_failed)
    print("Failed:", total_failed)
    print("Scenarios:", len(scenarios))
    print("Report:", REPORT_PATH)

    return 0 if total_failed == 0 else 1


def main() -> int:
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--requests",
        type=int,
        default=100,
    )

    args = parser.parse_args()

    if not 20 <= args.requests <= 500:
        parser.error("Requests must be between 20 and 500.")

    username = input("ServiceWatch username: ")
    password = getpass.getpass("ServiceWatch password: ")

    return asyncio.run(
        run(
            username,
            password,
            args.requests,
        )
    )


if __name__ == "__main__":
    raise SystemExit(main())
