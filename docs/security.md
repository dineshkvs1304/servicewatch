# Security and Operational Logging

ServiceWatch is designed as a local infrastructure monitoring
and operational automation platform running on Linux.

## Authentication

Protected application endpoints use HTTP Basic authentication.

Two local accounts are supported:

- Viewer: read-only monitoring and operational visibility.
- Operator: monitoring access and incident acknowledgement.

Passwords are stored as salted PBKDF2-SHA256 hashes using
600,000 iterations and independently generated salts.

Credential configuration is performed through:

    python -m scripts.configure_security

The environment configuration is excluded from version control.

## Authorization

Authentication is enforced through application middleware.
Modification requests require an operator account.

Sensitive incident operations also enforce authorization
through a route-level dependency.

Recovery execution and deployment execution remain restricted
to local workers and command-line tools.

## Audit Identity

Incident acknowledgement uses the authenticated principal's
username rather than an identity supplied by the client.

The legacy actor request field is retained for compatibility
but does not determine the audit identity.

Integration tests verify that forged identities, unauthorized
requests and duplicate acknowledgements are handled correctly.

## Browser Security

The application applies security controls including:

- Content Security Policy for the dashboard.
- Frame embedding restrictions.
- MIME sniffing protection.
- Referrer restrictions.
- Permissions Policy.
- Cache restrictions for protected responses.
- Origin and fetch metadata checks for modification requests.
- JSON content requirements for modification requests.

These controls are intended for the current local application
and are not a substitute for a complete production security
assessment.

## Recovery Privileges

Automated recovery is restricted by an explicit service
allowlist and a narrowly scoped sudoers rule.

Only nginx.service is currently approved for automated restart.

Recovery is disabled globally by default.

The development account may have additional administrative
privileges outside the ServiceWatch recovery configuration.

## Structured Logging

Application and worker logs use JSON formatting.

Operational records can include:

- UTC timestamp
- Severity level
- Logger name
- Process and thread identity
- Request correlation identifier
- Authenticated actor
- HTTP method and request path
- Response status
- Request duration

Log files rotate at 5 MiB with five backups per process.
Separate process files avoid competing rotations.

Common credential patterns are redacted before serialization.

## File Permissions

The local environment file uses permission 0600.
The log directory uses permission 0700.
Initial application log files use permission 0600.
The recovery sudoers configuration uses permission 0440.

## Deployment Boundaries

The API is intended to listen on 127.0.0.1:8000.

HTTP Basic authentication must not be exposed over unencrypted
remote network connections.

Production deployment would require HTTPS, stronger identity
management, authentication rate limiting, dedicated service
accounts and centralized operational logging.

## Known Limitations

- Authentication uses two configured local accounts.
- Authentication rate limiting is not implemented.
- Browser-managed Basic authentication has no explicit logout.
- Password verification adds processing cost to protected requests.
- Credential redaction is pattern-based and not exhaustive.
- Global log retention across process restarts is not implemented.
- Audit records are not cryptographically tamper-evident.
- Dedicated least-privilege operating system accounts are pending.
- Security-disabled mode must not be used in production.
- Automated security tests do not constitute a penetration test.

These limitations define the current implementation boundaries
and future hardening requirements.
