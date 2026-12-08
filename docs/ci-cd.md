# Continuous Integration and Build Verification

ServiceWatch uses GitHub Actions to automate application
validation, infrastructure provisioning, regression testing
and release packaging.

## Workflow Triggers

The primary CI workflow runs on pushes to main, pull requests
targeting main and manual workflow dispatch.

A separate security workflow runs weekly and can also be
triggered manually.

## Execution Environment

CI uses Ubuntu 24.04 and Python 3.12.

PostgreSQL, Nginx and OpenSSH are provisioned as native Linux
services rather than containerized infrastructure.

Python dependencies are installed using the recorded
dependency snapshot.

## Pipeline Jobs

The primary workflow contains three jobs:

1. Code quality and security analysis.
2. Linux integration and regression testing.
3. Release package construction and verification.

The first two jobs run independently. Release packaging
requires both jobs to complete successfully.

## Database Isolation

CI uses a dedicated PostgreSQL database named servicewatch_ci.

A database verification utility checks the environment,
database identity, database account and recovery configuration
before migration and test execution.

Development database credentials are not required by CI.

The configured CI credentials are intended exclusively for
disposable test infrastructure.

## Quality Gates

The pipeline checks:

- Dependency consistency.
- Ruff linting.
- Ruff formatting.
- Mypy application type checking.
- Bandit static security analysis.
- Dependency vulnerability auditing.
- Alembic migration consistency.
- Automated regression tests.
- Combined statement and branch coverage.
- Application smoke tests.

The configured combined coverage threshold is 85 percent.

## Application Smoke Tests

The smoke test starts the application on a dedicated local
port and checks health, readiness, authentication, dashboard
availability, service inventory and authorization behavior.

The temporary application process is terminated when the
smoke test exits.

## Release Packaging

The build utility creates a versioned source archive,
SHA-256 checksum and JSON release manifest.

Local credentials, logs, virtual environments and generated
test reports are excluded from release archives.

The verification utility validates the archive checksum
and rejects unsafe or unexpected archive members.

SHA-256 verifies integrity against the supplied checksum.
It does not independently establish publisher authenticity.

## Local CI Execution

Run:

    bash scripts/ci/run_local.sh

The local runner requires the dedicated CI database and
native Linux infrastructure to be available.

## Generated Artifacts

The GitHub Actions workflow uploads security reports,
JUnit test reports, coverage reports, application smoke
test logs and verified release archives.

Generated reports are excluded from source control.

## Dependency Maintenance

Dependabot is configured to propose updates for Python
dependencies and GitHub Actions.

Updates must pass the automated validation pipeline before
being accepted.

## Deployment Boundary

The pipeline builds and verifies a release package.

It does not automatically deploy ServiceWatch to a remote
production server.

The existing deployment and rollback subsystem is validated
separately through controlled operational demonstrations.

Remote deployment would require a dedicated target,
protected credentials, approval controls and additional
production hardening.

## Verification Status

Local CI execution and hosted GitHub Actions execution are
separate validation stages.

Hosted workflow success must be established after the
repository is published.
