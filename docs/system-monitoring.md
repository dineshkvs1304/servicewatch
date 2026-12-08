# System Monitoring

ServiceWatch collects resource metrics from the local Linux host
using psutil and operating system interfaces.

## Collected metrics

- CPU utilization and processor information
- Physical and logical CPU count
- System load averages
- Memory and swap utilization
- Root filesystem utilization
- Network traffic counters
- Process count and CPU-intensive processes
- Host uptime and boot time

## Collection model

The monitoring worker runs independently of the API server.
APScheduler triggers collection at a configurable interval.

The default collection interval is 15 seconds.

Overlapping executions within a worker are prevented using
max_instances=1. Missed executions are coalesced.

Only one monitoring worker should be run per host in the current
implementation.

## Persistence

CPU utilization, memory utilization, disk utilization, one-minute
load average and uptime are stored in PostgreSQL.

Detailed process information, network counters and additional
system information are available through the live metrics endpoint.

Database writes use explicit transaction boundaries.

## API endpoints

GET /api/v1/metrics/live

GET /api/v1/metrics/{host_id}/latest

GET /api/v1/metrics/{host_id}/history

## Failure handling

Processes may terminate while metrics are being collected.
Process enumeration handles these failures without interrupting
the remaining collection.

Database or collection failures are recorded through structured logs.
A failed scheduled execution does not terminate the monitoring worker.

## Running the worker

    python -m app.workers.monitor

## Manual collection

    python -m scripts.collect_metrics

## Current limitations

The current collector monitors the local Linux environment.

WSL metrics describe the Linux virtual environment and do not
necessarily represent the entire Windows host.

Network counters are cumulative rather than calculated transfer rates.

Historical retention policies and cross-host worker coordination
are not implemented yet.
