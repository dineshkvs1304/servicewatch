# Network Monitoring

ServiceWatch combines operating system service inspection
with application-level network availability checks.

## Supported checks

### HTTP

HTTP checks evaluate response status and time to response headers.

Responses between 200 and 399 are considered successful.
Redirects are not followed.

HTTP errors, connection failures and timeouts are classified
and returned as structured results.

### TCP

TCP checks attempt to establish a connection to a configured
IP address and port.

Connection refusal and timeout failures are distinguished.

A successful TCP connection does not guarantee that the
application protocol is functioning correctly.

### DNS

DNS checks resolve IPv4 address records using dnspython.

Resolution failures and timeouts are handled separately.
DNS resolution uses a bounded query lifetime.

## Combined health

Systemd and network observations are evaluated together.

A healthy systemd service with a failed network check is
classified as degraded.

Inactive and failed systemd states retain their classification.

A missing network configuration produces an unknown combined
state when systemd otherwise reports healthy.

## Persistence

Each scheduled inspection records systemd and network health
checks in PostgreSQL.

The current service status represents the combined evaluation.

Detailed DNS addresses and HTTP status codes are available
in live results. Historical records retain the check type,
success flag, latency and diagnostic message.

## Security boundaries

HTTP and TCP monitoring currently accept loopback IP addresses
only.

HTTP redirects are disabled and environment proxy configuration
is not inherited.

The API exposes diagnostics for registered services rather
than arbitrary user-supplied network targets.

The development API must remain bound to the loopback interface.

## API endpoints

    GET /api/v1/network/{service_id}/live
    GET /api/v1/network/{service_id}/health
    GET /api/v1/network/{service_id}/history

## Manual execution

    python -m scripts.check_network

## Failure testing

    python -m scripts.test_http_failure

The application failure test demonstrates that a successful
TCP connection can coexist with an HTTP 503 response.

Controlled Nginx shutdown tests demonstrate real service
and network outage detection.

## Current limitations

- HTTP and TCP monitoring are restricted to the local host.
- DNS monitoring currently resolves IPv4 records only.
- TCP checks do not perform application protocol handshakes.
- HTTP success does not validate response body content.
- HTTP timeouts apply to network operations rather than a
  strict end-to-end execution deadline.
- Incident creation and automated recovery are separate modules.
