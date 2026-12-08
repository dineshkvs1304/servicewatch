# Infrastructure Failure Simulation and Benchmarking

ServiceWatch includes controlled infrastructure failure
simulations and application performance benchmarks.

The benchmarks are intended for an isolated local Linux
development environment.

## Recovery Benchmark

The recovery benchmark deliberately stops the local Nginx
service and observes the resulting incident lifecycle.

The measured values include:

- Time from outage initiation to observed incident creation.
- Time from outage initiation to observed service restoration.
- Time from outage initiation to observed incident resolution.
- Recovery attempt outcomes.
- Successful recovery trial count.

The monitoring interval and consecutive failure thresholds
directly influence observed detection latency.

The benchmark polls at approximately one-second intervals.
Reported measurements therefore include polling delay.

Recovery must be enabled explicitly for the benchmark.
The service is restored during normal exception cleanup
if it remains inactive.

Forced process termination or machine failure may prevent
cleanup. The operator must verify service restoration.

## Deployment Benchmark

The deployment benchmark measures a successful release and
an intentionally unhealthy release.

The unhealthy release exercises deployment verification
and restoration of the previous healthy version.

Database deployment records must be inspected to confirm
the rollback outcome.

The reported rollback scenario duration includes command
startup, deployment, health verification and rollback.

It is not an isolated measurement of symlink replacement
or rollback execution alone.

## API Performance Benchmark

The API benchmark exercises six application endpoints at
concurrency levels of 1, 5, 10 and 20.

The default configuration produces 2,400 measured requests
across 24 scenarios, excluding warmup and preflight requests.

Measurements include:

- Successful and unsuccessful request counts.
- Request throughput.
- Mean successful request latency.
- P50, P95 and P99 successful request latency.
- Maximum successful request latency.
- HTTP response status distribution.

The benchmark uses a single local Uvicorn worker.

Protected endpoints include HTTP Basic authentication
and password verification overhead.

Public health endpoint performance is reported separately
from authenticated operational endpoint performance.

## Resource Monitoring

Resource monitoring samples CPU usage, resident memory
and thread counts for the selected API process.

Measurements describe the selected sampling window and
may include both active and idle periods.

## Environment

Benchmark reports record the operating system, kernel,
Python version, available memory and CPU inventory.

Results depend on hardware, database contents, monitoring
configuration and competing workloads.

## Reports

Generated benchmark reports are stored under:

    reports/benchmarks/

The consolidated report is:

    reports/benchmarks/summary.json

Generate it using:

    python -m scripts.benchmarks.summary

## Interpretation

Local benchmark results are not production service-level
guarantees.

Three successful recovery trials do not establish a
long-term reliability percentage.

The API load test is a controlled local experiment,
not a distributed production traffic simulation.

Reported metrics should retain their workload,
environment and measurement context.
