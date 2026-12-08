# Infrastructure Operations Dashboard

ServiceWatch includes a browser-based operations console
served directly by the FastAPI application.

## Access

    http://localhost:8000/dashboard

The dashboard uses HTML, CSS, vanilla JavaScript and Chart.js.

No separate frontend build process is required.

## Dashboard sections

### Overview

Displays infrastructure inventory, latest service states,
incident counts, recovery attempts, deployment history
and historical host resource utilization.

### Services

Displays registered infrastructure services, configured
health checks, sampled availability and recovery opt-in.

Enabled local services can be inspected using the live
combined health endpoint.

Recovery opt-in does not imply that global automatic
recovery is currently enabled.

### Incidents

Displays incident history and supports status filtering.

Open incidents can be acknowledged through the existing
incident acknowledgement endpoint.

### Recovery

Displays recovery attempt history, command exit codes,
recorded outcomes and aggregate recovery statistics.

### Deployments

Displays versioned release history, previous versions,
deployment results and rollback outcomes.

Deployment execution remains restricted to the local CLI.

### Audit timeline

Displays persisted operational events with filtering
and offset-based pagination.

## Data refresh

The active dashboard section refreshes every 15 seconds
when automatic refresh is enabled and the browser tab
is visible.

Overlapping scheduled refreshes are prevented.

A manual refresh button is also provided.

Failed refreshes display an error and indicate that
previously displayed data may be stale.

## Historical charts

Chart.js renders CPU, memory and disk observations.

The selected time window controls the requested history.

The chart displays up to 1000 recent observations within
the selected window. It does not interpolate missing
observations or calculate time-weighted resource usage.

## Availability

Availability represents the percentage of successful
recorded checks matching the configured service check type.

It is not an exact uptime measurement or an SLA guarantee.

## Static dependencies

Chart.js version 4.4.8 is served locally.

The corresponding third-party license is retained under
app/static/vendor.

## Security boundaries

The dashboard currently assumes a trusted local environment.

Dynamic values are rendered using DOM text operations.

Privileged recovery and deployment execution are not
exposed through the dashboard.

Incident acknowledgement uses the existing local API
and is not yet authenticated.

Authentication and authorization are addressed in the
security hardening phase.

## Validation

Server-side tests verify HTML responses, navigation sections,
static assets, cache policy and existing API compatibility.

Browser interaction and chart rendering are verified
through manual acceptance testing.

## Current limitations

- No authenticated operator sessions.
- No browser-based automated end-to-end tests.
- No WebSocket or server-sent event streaming.
- Refreshes are polling-based.
- Historical charts are bounded to recent observations.
- Overview requests depend on multiple API responses.
- Service states represent the latest recorded observation.
- A connected API does not guarantee the monitoring worker
  is running or that its observations are recent.
