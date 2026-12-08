# Incident Management

ServiceWatch converts persistent infrastructure health
failures into tracked operational incidents.

## Detection

Incident evaluation uses combined systemd and network
observations rather than individual probe results.

The default failure threshold is two consecutive
unhealthy observations.

The default resolution threshold is two consecutive
healthy observations.

Both thresholds are configurable through environment
variables.

## Incident lifecycle

    OPEN -> ACKNOWLEDGED -> RESOLVED

An open incident can also resolve without acknowledgement.

The recovering state is reserved for automated recovery.

## Severity classification

- Critical: PostgreSQL service reported inactive or failed.
- High: Other registered services reported inactive or failed.
- Medium: Degraded or unknown service health.

Severity can escalate while an incident remains active.

These classifications represent development policy rather
than measured business impact.

## Duplicate prevention

A PostgreSQL partial unique index prevents multiple active
incidents for the same service.

Service-level row locking serializes incident evaluation.

Repeated unhealthy observations update the existing incident
instead of creating additional incidents.

## Automatic resolution

The monitoring worker resolves active incidents after the
configured number of consecutive healthy observations.

Manual acknowledgement does not prevent automatic resolution.

## Audit trail

Incident lifecycle operations create audit records:

- incident.created
- incident.acknowledged
- incident.escalated
- incident.resolved

Audit records include the actor label, operation, resource
identifier, timestamp and contextual details.

## Operational statistics

MTTR is calculated from incident creation to resolution.

Observed detection delay is calculated from the first
qualifying failed observation to incident creation.

The observed detection delay does not represent exact
outage-start-to-detection latency.

## API endpoints

    GET /api/v1/incidents
    GET /api/v1/incidents/statistics
    GET /api/v1/incidents/{incident_id}
    POST /api/v1/incidents/{incident_id}/acknowledge
    GET /api/v1/incidents/{incident_id}/audit

## Failure testing

A controlled Nginx outage verifies incident creation,
deduplication, acknowledgement, restoration detection,
automatic resolution and audit persistence.

## Current limitations

- Monitoring is restricted to the local Linux environment.
- Incident severity follows a predefined policy.
- Unknown observations count as unhealthy.
- Audit actor labels are not authenticated identities.
- Incident statistics currently aggregate records in memory.
- The monitoring database is also a monitored dependency.
- A database outage can prevent incident persistence.
- Automated recovery is implemented separately.
- The API must remain restricted to loopback access.
