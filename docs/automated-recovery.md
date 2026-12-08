# Automated Recovery

ServiceWatch supports policy-controlled recovery of failed
local Linux services.

Recovery is disabled by default and requires explicit
global and service-level configuration.

## Recovery workflow

1. The monitoring worker detects consecutive failures.
2. The incident engine creates an active incident.
3. Recovery policies are evaluated.
4. A recovery attempt is reserved in PostgreSQL.
5. A restricted systemd restart command is executed.
6. Systemd and network health are verified.
7. The attempt result and audit events are persisted.
8. Normal monitoring resolves the incident after the
   configured healthy observation threshold.

## Recovery policy

A recovery attempt requires:

- Global recovery enabled.
- Registered service enabled.
- Service-level automatic recovery enabled.
- Local registered host.
- Allowlisted systemd unit.
- Recoverable service status.
- No existing running recovery attempt.
- Remaining retry allowance.
- Completed cooldown period.

The default maximum is three attempts per incident.
The default cooldown is 60 seconds after the last attempt.

## Operating system permissions

The development implementation permits automatic restart
of nginx.service only.

The worker runs as an unprivileged Linux user.

A narrowly scoped sudoers rule permits the exact command:

    /usr/bin/systemctl restart nginx.service

The executor uses fixed argument lists, non-interactive
sudo and a subprocess timeout.

Shell execution is not used.

PostgreSQL and SSH remain monitoring-only services.

## Recovery verification

A successful restart command does not automatically imply
successful service recovery.

The service must also pass systemd and network health
verification.

Verification attempts are bounded.

Incident resolution remains the responsibility of the
normal monitoring and incident lifecycle engine.

## Persistence

Recovery attempts are stored in PostgreSQL with:

- Incident identifier.
- Attempt number.
- Recovery action.
- Execution status.
- Exit code.
- Command output and error.
- Start and finish timestamps.

Recovery reservations are committed before command execution.

## Audit events

- recovery.started
- recovery.succeeded
- recovery.failed

## API endpoints

    GET /api/v1/recovery/attempts
    GET /api/v1/recovery/statistics
    GET /api/v1/recovery/attempts/{attempt_id}
    GET /api/v1/recovery/incidents/{incident_id}/attempts
    GET /api/v1/recovery/policies/{service_id}

Recovery APIs are read-only.

## Configuration

    RECOVERY_ENABLED=false
    RECOVERY_MAX_ATTEMPTS=3
    RECOVERY_COOLDOWN_SECONDS=60

Enable Nginx recovery:

    python -m scripts.configure_recovery Nginx enable

Disable Nginx recovery:

    python -m scripts.configure_recovery Nginx disable

The monitoring worker must be restarted after changes
to environment configuration.

## Testing

Unit tests validate policy decisions, command construction,
timeout handling and service allowlisting.

Integration tests validate attempt reservation, persistence,
cooldowns, retry limits and audit events using mocked
command execution.

A controlled Nginx outage demonstrates real automatic
service restoration.

## Current limitations

- Recovery is restricted to local Nginx.
- Retry limits apply per incident, not across all incidents.
- Recovery is synchronous within the service monitoring job.
- A worker crash can leave a running recovery reservation.
- Stale reservations require reconciliation before retrying.
- Database availability is required for recovery coordination.
- A timed-out systemctl client does not guarantee that the
  underlying systemd operation has been cancelled.
- The implementation does not provide exactly-once command
  execution across database and operating system failures.
- Recovery success rates from development tests are not
  production reliability measurements.
