# Operational API

The operational API consolidates infrastructure monitoring
data into a small set of endpoints suitable for dashboards
and operational clients.

## Infrastructure overview

    GET /api/v1/operations/overview

Returns registered hosts, service states, active incidents,
recovery attempts, deployment outcomes, historical record
counts and the latest metric for each enabled host.

## Host inventory

    GET /api/v1/operations/hosts

Returns registered hosts and their associated service counts.

## Service availability

    GET /api/v1/operations/availability?hours=24

Availability is calculated from successful health checks
divided by total health checks within the requested window.

Only checks matching the configured service check type are
included in the availability calculation.

Services without matching observations return null
availability instead of an assumed healthy state.

The supported time window is one to 168 hours.

This is sampled availability, not exact time-based uptime.

## Historical metrics

    GET /api/v1/operations/hosts/1/trends?hours=24&limit=300

Returns chronological metric points and aggregate CPU,
memory and disk utilization statistics.

Aggregate statistics cover the requested time window.
Returned points are limited to the most recent observations.

## Operational timeline

    GET /api/v1/operations/timeline?limit=50&offset=0

The timeline combines persisted audit events.

Supported filters:

- resource_type
- outcome
- limit
- offset

Detailed audit payloads are omitted from this endpoint.

## Service health history

    GET /api/v1/operations/services/1/checks

Supported filters:

- success
- check_type
- limit
- offset

Pagination is performed by the database.

## Pagination

Paginated responses contain:

- total
- limit
- offset
- has_more
- items

Records are ordered by timestamp and identifier to provide
deterministic ordering for a fixed dataset.

Offset pagination can shift when new records are inserted
between requests.

## Request tracing

Requests receive an X-Request-ID response header.

Clients may supply a valid request identifier, which is
preserved for correlation across client and server logs.

Invalid identifiers are replaced with generated values.

Normal responses also include X-Response-Time-Ms.

Response duration measures application processing time,
not complete network transfer time.

## Error handling

HTTP errors retain the existing detail response field.

Validation errors omit raw input values.

Database failures return a generic unavailable response.

Unexpected application failures return a generic internal
server error response.

## Security boundaries

Operational endpoints are read-only.

The API currently assumes a trusted local environment.
Authentication and authorization are addressed separately.

Deployment execution and privileged service recovery are
not exposed through these new endpoints.

## Current limitations

- Availability is based on sampled health checks.
- Monitoring gaps are not classified as downtime.
- Disabled services may retain historical availability.
- Metric trends return recent observations rather than
  time-bucketed downsampling.
- Offset pagination is not snapshot-consistent.
- Overview queries do not share a guaranteed point-in-time
  database snapshot.
- Unexpected errors may not contain response-time headers.
- Request identifiers are correlation values, not credentials.
