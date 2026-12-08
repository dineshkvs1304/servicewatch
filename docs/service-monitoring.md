# Linux Service Monitoring

ServiceWatch inspects registered Linux services using systemd
and stores service health observations in PostgreSQL.

## Monitored services

The initial development environment includes:

- Nginx
- PostgreSQL
- OpenSSH

Additional services can be registered in the infrastructure database.

## Service inspection

The monitoring engine uses systemctl show to retrieve:

- Load state
- Active state
- Substate
- Main process ID
- Automatic restart count
- Main process exit status
- Execution result

Systemd commands use argument lists rather than shell execution.

Service unit names are validated before command execution.
Command execution is bounded by a configurable timeout.

## Service states

| State | Description |
| --- | --- |
| healthy | Loaded and active with an accepted substate |
| inactive | Service is not running |
| failed | Systemd reports a failed service |
| degraded | Transitional or unexpected active state |
| unknown | Inspection failed or unit is unavailable |

A healthy systemd state does not guarantee application-level
availability. Network checks are implemented separately.

PostgreSQL may report active/exited because its umbrella unit
does not directly represent the database server process.

## Persistence

Each inspection creates a health_checks record and updates
the current status of the registered service.

Database transactions ensure the status update and associated
health record are committed together.

## Background execution

Service checks and system resource collection run as separate
scheduled jobs in the monitoring worker.

Failures are recorded using structured logging.

## API endpoints

    GET /api/v1/services
    GET /api/v1/services/{service_id}
    GET /api/v1/services/{service_id}/live
    GET /api/v1/services/{service_id}/history
    GET /api/v1/services/{service_id}/logs

## Journal access

Recent service logs can be retrieved using journalctl.

Journal access depends on the operating system permissions
of the ServiceWatch process.

The application does not require unrestricted sudo access.

## Manual inspection

    python -m scripts.check_services

## Controlled outage testing

The development environment supports controlled Nginx
shutdown and restoration tests.

The monitoring worker records the inactive state and
subsequent healthy state in PostgreSQL.

## Current limitations

- Monitoring is restricted to the local Linux host.
- Systemd inspection latency is not network latency.
- Restart counters represent systemd-reported automatic restarts.
- Detailed process and restart properties are available live.
- Historical records retain the core health check result.
- Automatic incident creation and recovery are not implemented yet.
- The development API is intended for loopback access only.
