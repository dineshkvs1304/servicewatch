# ServiceWatch

[![ServiceWatch CI](https://github.com/dineshkvs1304/servicewatch/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/dineshkvs1304/servicewatch/actions/workflows/ci.yml)

### Linux Infrastructure Monitoring and Automated Recovery

ServiceWatch is an infrastructure monitoring and operations
platform designed to observe Linux services, identify failures,
manage incidents, automate controlled recovery and validate
application deployments.

It combines system-level monitoring, network health checks,
persistent incident management, policy-driven service recovery
and deployment verification within a single operational platform.

The project runs on native Linux infrastructure using Python,
FastAPI, PostgreSQL and systemd.

---

## Overview

Infrastructure failures often require operators to inspect
system metrics, examine service logs, verify network connectivity
and manually restart affected services.

ServiceWatch brings these operations together through a
background monitoring worker, persistent operational records
and a centralized dashboard.

The platform distinguishes between service process failures
and network-level availability problems, records incident
transitions and executes recovery actions only when the
configured policy permits them.

The deployment subsystem provides versioned release management,
artifact integrity verification, health-based validation and
automatic rollback to the previous release.

## Engineering Results

The following results were measured in a local WSL2 Linux
environment using native PostgreSQL and Nginx.

| Metric | Result |
|---|---:|
| Automated tests passed | 375 |
| Combined statement and branch coverage | 88.22% |
| Branch coverage | 75.00% |
| REST API endpoints | 35 |
| Local quality checks passed | 7/7 |
| Application smoke checks passed | 10/10 |
| Measured API requests | 2,400 |
| API request failures | 0 |
| API concurrency scenarios | 24 |
| Maximum tested concurrency | 20 |
| Successful Nginx recovery trials | 3/3 |
| Mean outage detection time | 18.67 seconds |
| Mean service restoration time | 19.03 seconds |
| Mean incident resolution time | 49.61 seconds |

These results describe controlled local experiments rather
than production service-level guarantees.

Detailed benchmark evidence is available in
[docs/evidence/benchmark-results.json](docs/evidence/benchmark-results.json).

## Core Capabilities

### Infrastructure Monitoring

- CPU, memory, disk and system load monitoring.
- System uptime and process-level resource inspection.
- Persistent metric collection and historical analysis.
- Scheduled monitoring with overlapping execution controls.
- Infrastructure inventory and service availability reporting.

### Linux Service Monitoring

- Native systemd service inspection.
- Active, inactive, failed and degraded state classification.
- Process identifiers and restart information.
- Service-level diagnostic log retrieval through journalctl.
- Combined service and network health evaluation.

### Network Monitoring

- HTTP endpoint health checks.
- TCP connectivity checks.
- DNS resolution checks.
- Network response latency measurement.
- Configured timeout and failure handling.
- Restricted HTTP and TCP monitoring targets.

### Incident Management

- Consecutive failure detection thresholds.
- Automatic incident creation.
- Severity classification and escalation.
- Incident acknowledgement and resolution.
- Persistent incident history and audit records.
- Incident statistics and observed recovery measurements.

### Automated Recovery

- Explicit global recovery enablement.
- Service-level recovery opt-in.
- Restricted service restart allowlist.
- Recovery attempt limits and cooldown policies.
- Post-recovery service verification.
- Persistent recovery attempt records.

### Deployment Management

- Versioned application release artifacts.
- SHA-256 artifact integrity verification.
- Release staging and validation.
- Atomic active-release symlink replacement.
- Health-based deployment verification.
- Automatic rollback to the previous release.
- Deployment history and audit records.

### Operations Dashboard

- Infrastructure overview.
- Historical resource utilization charts.
- Service health and diagnostic information.
- Active and resolved incidents.
- Recovery attempt statistics.
- Deployment history.
- Operational audit timeline.

## Dashboard Preview

### Infrastructure Overview

![Infrastructure Overview](docs/screenshots/overview.png)

### Service Monitoring

![Service Monitoring](docs/screenshots/services.png)

### Incident Management

![Incident Management](docs/screenshots/incidents.png)

### Automated Recovery

![Automated Recovery](docs/screenshots/recovery.png)

### Deployment Management

![Deployment Management](docs/screenshots/deployments.png)

### Audit Timeline

![Audit Timeline](docs/screenshots/timeline.png)

## System Architecture

```mermaid
flowchart TD
    Operator[Operator or Viewer]
    Dashboard[Operations Dashboard]
    API[FastAPI Application]
    Security[Authentication and Authorization]
    Worker[Scheduled Monitoring Worker]

    subgraph Monitoring
        System[System Metrics]
        Services[Systemd Inspection]
        Network[Network Health Checks]
    end

    subgraph Operations
        Incidents[Incident Management]
        Policy[Recovery Policy]
        Executor[Recovery Executor]
        Deployment[Deployment Manager]
        Verification[Health Verification]
    end

    Database[(PostgreSQL)]
    Linux[Linux Infrastructure]
    Releases[Versioned Release Directory]

    Operator --> Dashboard
    Dashboard --> API
    API --> Security
    Security --> Database

    Worker --> System
    Worker --> Services
    Worker --> Network

    System --> Linux
    Services --> Linux
    Network --> Linux

    System --> Database
    Services --> Incidents
    Network --> Incidents

    Incidents --> Database
    Incidents --> Policy
    Policy --> Executor
    Executor --> Linux
    Executor --> Verification
    Verification --> Database

    Deployment --> Releases
    Deployment --> Verification
    Deployment --> Database
```

The monitoring worker operates independently of the API
process. PostgreSQL stores infrastructure metrics, health
observations, incidents, recovery attempts, deployment
records and audit events.

The API provides access to operational data without requiring
the dashboard to interact directly with Linux services or
the database.

## Monitoring and Incident Lifecycle

```mermaid
flowchart TD
    Start[Scheduled Monitoring Cycle]
    Inspect[Inspect Linux Service]
    Network[Perform Network Health Check]
    Evaluate[Evaluate Combined Health]
    Healthy{Service Healthy?}
    Failure[Record Failed Observation]
    Threshold{Failure Threshold Reached?}
    Incident[Create or Update Incident]
    Policy{Recovery Permitted?}
    Restart[Execute Restricted Restart]
    Verify[Verify Service Health]
    Record[Record Recovery Outcome]
    Resolution[Evaluate Resolution Threshold]
    Finish[Persist Operational State]

    Start --> Inspect
    Inspect --> Network
    Network --> Evaluate
    Evaluate --> Healthy

    Healthy -->|Yes| Resolution
    Healthy -->|No| Failure
    Failure --> Threshold

    Threshold -->|No| Finish
    Threshold -->|Yes| Incident
    Incident --> Policy

    Policy -->|No| Finish
    Policy -->|Yes| Restart
    Restart --> Verify
    Verify --> Record
    Record --> Finish

    Resolution --> Finish
```

Consecutive observations are used to reduce unnecessary
incident creation caused by transient failures.

Recovery execution is separated from failure detection.
An incident does not automatically authorize a restart.

The recovery policy evaluates global configuration,
service eligibility, allowed units, previous attempts
and cooldown conditions before executing an action.

## Deployment and Rollback

```mermaid
flowchart TD
    Artifact[Release Artifact]
    Integrity[Verify SHA-256 and Content]
    Valid{Artifact Valid?}
    Reject[Reject Artifact]
    Stage[Stage Versioned Release]
    Previous[Record Previous Active Version]
    Activate[Switch Active Release]
    Check[Verify Release Health]
    Healthy{Health Verification Passed?}
    Success[Record Successful Deployment]
    Rollback[Restore Previous Release]
    Verify[Verify Restored Release]
    Audit[Persist Deployment and Audit Records]

    Artifact --> Integrity
    Integrity --> Valid

    Valid -->|No| Reject
    Valid -->|Yes| Stage

    Stage --> Previous
    Previous --> Activate
    Activate --> Check
    Check --> Healthy

    Healthy -->|Yes| Success
    Healthy -->|No| Rollback

    Rollback --> Verify
    Verify --> Audit
    Success --> Audit
```

Releases are stored in separate versioned directories.
The active release is selected through a symbolic link.

If the newly activated release fails health verification,
the deployment manager restores the previous release and
verifies its health.

The current deployment implementation targets a local
Nginx-served demonstration application.

## Database Design

```mermaid
erDiagram
    HOSTS ||--o{ SERVICES : contains
    HOSTS ||--o{ SYSTEM_METRICS : records
    SERVICES ||--o{ HEALTH_CHECKS : produces
    SERVICES ||--o{ INCIDENTS : generates
    INCIDENTS ||--o{ RECOVERY_ATTEMPTS : tracks
    SERVICES ||--o{ DEPLOYMENTS : receives

    HOSTS {
        int id PK
        string hostname
        string address
        boolean enabled
    }

    SERVICES {
        int id PK
        int host_id FK
        string name
        string unit_name
        string check_type
        string status
        boolean auto_recover
    }

    SYSTEM_METRICS {
        int id PK
        int host_id FK
        float cpu_percent
        float memory_percent
        float disk_percent
        datetime recorded_at
    }

    HEALTH_CHECKS {
        int id PK
        int service_id FK
        boolean success
        float latency_ms
        datetime checked_at
    }

    INCIDENTS {
        int id PK
        int service_id FK
        string severity
        string status
        datetime detected_at
        datetime resolved_at
    }

    RECOVERY_ATTEMPTS {
        int id PK
        int incident_id FK
        int attempt_number
        string status
        datetime started_at
    }

    DEPLOYMENTS {
        int id PK
        int service_id FK
        string version
        string previous_version
        string status
    }

    AUDIT_LOGS {
        int id PK
        string actor
        string action
        string resource_type
        string resource_id
        string outcome
        datetime created_at
    }
```

Audit records use resource identifiers to associate
operational actions with their corresponding entities.

Database schema changes are managed through Alembic.

## Technology Stack

| Layer | Technology |
|---|---|
| Programming language | Python 3.12 |
| API framework | FastAPI |
| Application server | Uvicorn |
| Database | PostgreSQL |
| ORM | SQLAlchemy |
| Schema migrations | Alembic |
| Data validation | Pydantic |
| Linux infrastructure | Ubuntu, systemd |
| Resource monitoring | psutil |
| Network monitoring | HTTPX, sockets, dnspython |
| Background scheduling | APScheduler |
| Web server | Nginx |
| Dashboard | HTML, CSS, JavaScript, Chart.js |
| Automation | Bash and Python |
| Testing | Pytest |
| Static analysis | Ruff, Mypy, Bandit |
| Dependency auditing | pip-audit |
| Continuous integration | GitHub Actions |

## Repository Structure

```text
servicewatch/
├── app/
│   ├── api/
│   │   └── routes/
│   ├── core/
│   ├── db/
│   ├── deployment/
│   ├── incidents/
│   ├── models/
│   ├── monitoring/
│   ├── recovery/
│   ├── schemas/
│   ├── services/
│   ├── static/
│   ├── templates/
│   └── workers/
├── alembic/
├── config/
├── scripts/
│   ├── benchmarks/
│   └── ci/
├── systemd/
├── tests/
│   ├── unit/
│   └── integration/
├── docs/
├── .github/
│   └── workflows/
├── .env.example
├── alembic.ini
├── pyproject.toml
├── requirements.txt
├── requirements-dev.txt
└── requirements-lock.txt
```

Application modules are separated by operational
responsibility. Monitoring, recovery and deployment logic
remain independent of API route handlers.

## Installation

### Prerequisites

- Ubuntu 24.04 or an equivalent compatible Linux environment.
- Python 3.12.
- PostgreSQL.
- systemd.
- Nginx.
- OpenSSH server.
- Git.

WSL2 can be used when systemd is enabled.

### Clone the repository

```bash
git clone https://github.com/dineshkvs1304/servicewatch.git
cd servicewatch
```

### Install Linux dependencies

```bash
sudo apt-get update

sudo apt-get install -y \
    python3 \
    python3-venv \
    python3-pip \
    postgresql \
    postgresql-contrib \
    nginx \
    openssh-server \
    build-essential \
    libpq-dev \
    curl \
    jq \
    dnsutils
```

### Start infrastructure services

```bash
sudo systemctl start postgresql
sudo systemctl start nginx
sudo systemctl start ssh

systemctl is-active postgresql nginx ssh
```

### Configure Python

```bash
python3 -m venv .venv
source .venv/bin/activate

python -m pip install --upgrade pip
python -m pip install -r requirements-lock.txt
python -m pip check
```

### Configure PostgreSQL

Create a dedicated database role and database:

```bash
sudo -u postgres psql
```

```sql
CREATE ROLE servicewatch_user LOGIN;
\password servicewatch_user

CREATE DATABASE servicewatch
OWNER servicewatch_user;
```

Exit PostgreSQL:

```sql
\q
```

### Configure the application

```bash
cp .env.example .env
chmod 600 .env
```

Update DATABASE_URL in .env using the database credentials
created during installation.

Special characters in database passwords must be URL encoded
when constructing the database connection URL.

Keep automated recovery disabled until the service inventory
and recovery permissions have been reviewed.

Configure operator and viewer credentials:

```bash
python -m scripts.configure_security
```

### Initialize the database

```bash
alembic upgrade head
alembic check

python -m scripts.seed
```

### Start the API

```bash
python -m uvicorn app.main:app \
    --host 127.0.0.1 \
    --port 8000
```

### Start the monitoring worker

Open a separate terminal:

```bash
source .venv/bin/activate

RECOVERY_ENABLED=false \
python -m app.workers.monitor
```

### Access the application

| Interface | Address |
|---|---|
| Application | http://127.0.0.1:8000 |
| Operations dashboard | http://127.0.0.1:8000/dashboard |
| API documentation | http://127.0.0.1:8000/docs |
| Health endpoint | http://127.0.0.1:8000/health |
| Readiness endpoint | http://127.0.0.1:8000/ready |

Protected interfaces require the configured credentials.

The deployment demonstration and automated restart
functionality require additional local infrastructure
configuration and explicit operator authorization.

## API Reference

The application exposes 35 REST API operations.

Representative endpoints are listed below.

| Method | Endpoint | Description |
|---|---|---|
| GET | /health | Application health |
| GET | /ready | Database readiness |
| GET | /api/v1/metrics/live | Current system metrics |
| GET | /api/v1/services | Service inventory |
| GET | /api/v1/services/{id}/live | Live service inspection |
| GET | /api/v1/services/{id}/logs | Service diagnostic logs |
| GET | /api/v1/network/{id}/health | Combined service health |
| GET | /api/v1/incidents | Incident inventory |
| GET | /api/v1/incidents/statistics | Incident statistics |
| POST | /api/v1/incidents/{id}/acknowledge | Acknowledge incident |
| GET | /api/v1/recovery/attempts | Recovery attempt history |
| GET | /api/v1/recovery/statistics | Recovery statistics |
| GET | /api/v1/deployments | Deployment history |
| GET | /api/v1/deployments/active | Active release |
| GET | /api/v1/operations/overview | Infrastructure overview |
| GET | /api/v1/operations/availability | Sampled availability |
| GET | /api/v1/operations/timeline | Operational audit timeline |

The generated OpenAPI documentation provides the complete
request and response contracts.

### Example Requests

Check application readiness:

```bash
curl http://127.0.0.1:8000/ready
```

Retrieve registered services:

```bash
curl -u operator \
    http://127.0.0.1:8000/api/v1/services
```

Retrieve infrastructure statistics:

```bash
curl -u operator \
    http://127.0.0.1:8000/api/v1/operations/overview
```

Curl prompts for the account password rather than requiring
it to be embedded in the command.

## Security Design

ServiceWatch includes the following security controls:

- HTTP Basic authentication for protected interfaces.
- Operator and viewer access roles.
- PBKDF2 password hashing with random salts.
- Restricted service restart commands.
- Explicit recovery enablement.
- Request identifier propagation.
- Structured application logging.
- Sensitive information redaction for recognized patterns.
- Security response headers.
- Request validation and sanitized error responses.
- Restricted network monitoring targets.
- Local environment credential exclusion from source control.

Automated recovery is disabled by default.

The application is intended to bind to the local loopback
interface during development. HTTP Basic authentication
requires TLS when used over untrusted networks.

The existing security controls do not constitute a complete
production security architecture.

## Testing and Quality Assurance

The automated test suite covers monitoring components,
network checks, incident transitions, recovery policies,
deployment validation, database integration, API behavior,
authentication and dashboard delivery.

Run the regression suite:

```bash
python -m pytest -q
```

Run coverage analysis:

```bash
python -m pytest \
    --cov=app \
    --cov-branch \
    --cov-fail-under=85
```

Run source validation:

```bash
python -m ruff check .
python -m ruff format --check .
python -m mypy app
python -m pip check
```

The measured test baseline contains 375 passing tests
with 88.22 percent combined coverage.

The background worker and portions of the recovery service
remain areas for additional automated test coverage.

## Continuous Integration

```mermaid
flowchart TD
    Trigger[Push or Pull Request]

    Quality[Code Quality and Security]
    Integration[Linux Integration Tests]

    Lint[Ruff and Mypy]
    Audit[Bandit and Dependency Audit]

    Database[Native PostgreSQL Provisioning]
    Migration[Migration Validation]
    Tests[Regression and Coverage Tests]
    Smoke[Application Smoke Tests]

    Package[Build Release Package]
    Checksum[Verify Archive and SHA-256]
    Artifacts[Upload Build Artifacts]

    Trigger --> Quality
    Trigger --> Integration

    Quality --> Lint
    Lint --> Audit

    Integration --> Database
    Database --> Migration
    Migration --> Tests
    Tests --> Smoke

    Audit --> Package
    Smoke --> Package

    Package --> Checksum
    Checksum --> Artifacts
```

The CI configuration uses Ubuntu runners and native Linux
services rather than containerized infrastructure.

An isolated PostgreSQL database is used for regression
testing and migration validation.

Release packaging runs only after the quality and
integration jobs complete successfully.

The repository also includes scheduled security auditing
and dependency update automation.

Run the local CI pipeline after provisioning its dedicated
database as described in the CI documentation:

```bash
bash scripts/ci/run_local.sh
```

The pipeline builds and verifies release packages. Remote
production deployment is outside its current scope.

## Performance Evaluation

### Infrastructure Recovery

Three controlled Nginx outages were performed to evaluate
failure detection and automated recovery.

| Trial | Detection | Restoration | Resolution |
|---|---:|---:|---:|
| 1 | 23.377 s | 23.391 s | 53.585 s |
| 2 | 16.304 s | 17.357 s | 47.679 s |
| 3 | 16.316 s | 16.327 s | 47.555 s |
| Mean | 18.666 s | 19.025 s | 49.606 s |

All three trials completed successfully on the first
recovery attempt.

The observed timings include monitoring interval effects
and benchmark polling delay.

### API Performance

The API benchmark executed 2,400 measured requests across
six endpoints and four concurrency levels.

| Measurement | Result |
|---|---:|
| Total requests | 2,400 |
| Successful requests | 2,400 |
| Failed requests | 0 |
| Concurrency levels | 1, 5, 10, 20 |
| Best public health throughput | 306.13 requests/s |
| P95 in that public scenario | 24.86 ms |
| Best authenticated throughput | 11.76 requests/s |
| P95 in that authenticated scenario | 996.30 ms |

Public and authenticated throughput are reported separately
because protected endpoints include password verification
and operational data access.

Repeated password verification introduces substantial
computational overhead in the current authentication design.

### Resource Consumption

The API process was sampled over a 60-second window.

| Measurement | Result |
|---|---:|
| Mean resident memory | 104.42 MB |
| Peak resident memory | 104.48 MB |
| Samples collected | 60 |

The sampling window may contain both active and idle periods.

### Benchmark Environment

- WSL2 Linux.
- Python 3.12.3.
- Eight logical CPU cores.
- Four reported physical CPU cores.
- Approximately 7.64 GB of Linux-visible memory.
- Native PostgreSQL.
- Single Uvicorn worker.

These results should not be extrapolated directly to
distributed infrastructure or production traffic.

## Operational Safety

ServiceWatch restricts automated recovery to explicitly
approved Linux services.

Recovery requires both global enablement and service-level
eligibility.

Controlled failure simulations should only be performed
against isolated development infrastructure.

The benchmark utilities intentionally interrupt the local
Nginx service. They must not be executed against shared
or production systems.

## Engineering Trade-offs and Limitations

The current implementation focuses on a single Linux host
and a local deployment target.

Important limitations include:

- No distributed monitoring agents.
- No high-availability control plane.
- No production-grade identity provider integration.
- No distributed recovery coordination.
- No complete crash reconciliation for interrupted actions.
- Limited long-term operational data retention controls.
- No automatic deployment to remote production servers.
- Incomplete automated coverage of the monitoring worker.
- Authentication overhead under concurrent workloads.

Potential extensions include remote monitoring agents,
durable worker coordination, recovery reconciliation,
metrics retention policies and external identity integration.

## Documentation

Additional technical documentation and benchmark evidence
are available in the docs directory.

The documentation covers operational workflows, API
behavior, testing, deployment, security and CI execution.

## Project Scope

ServiceWatch is an independently developed infrastructure
automation project intended to explore Linux operations,
backend engineering, monitoring, incident management,
recovery automation and reliable software delivery.

It is not a managed production monitoring service.

## Author

K. Venkata Sai Dinesh

GitHub: https://github.com/dineshkvs1304
