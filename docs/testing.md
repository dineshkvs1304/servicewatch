# Testing and Quality Assurance

ServiceWatch uses automated unit and integration tests
to verify infrastructure monitoring, incident management,
recovery policies, deployment workflows and API behavior.

## Test Organization

Unit tests are maintained in tests/unit.

Integration tests are maintained in tests/integration.

Integration tests require the configured PostgreSQL
database and, where applicable, local infrastructure.

## Running Tests

Run the complete regression suite:

    python -m pytest -q

Run unit tests:

    python -m pytest tests/unit -q

Run integration tests:

    python -m pytest tests/integration -q

## Coverage Analysis

Coverage reports include statement and branch coverage.

Run:

    python -m pytest --cov=app --cov-branch \
        --cov-report=term-missing \
        --cov-report=html:reports/coverage/html \
        --cov-report=json:reports/coverage/coverage.json

Inspect modules with the lowest coverage:

    python -m scripts.coverage_summary

The initial combined coverage target is 85 percent.

Coverage is used to identify untested execution paths.
A high coverage percentage does not independently establish
correctness or production reliability.

## Static Analysis

Ruff verifies code formatting and linting.

Mypy verifies application type annotations.

Bandit identifies potentially unsafe Python code patterns.

Security findings are reviewed individually because
infrastructure management requires intentional interaction
with operating system commands.

## Dependency Auditing

pip-audit checks installed Python packages against
known vulnerability records.

The audit requires access to an external vulnerability
information service.

Dependency consistency and vulnerability auditing are
separate checks.

## Automated Quality Gate

Run:

    python -m scripts.quality_gate

The quality gate executes dependency consistency checks,
linting, formatting, type checking, regression tests,
coverage measurement and security analysis.

A nonzero exit status indicates that at least one
required check failed.

Generated reports are stored under reports and excluded
from version control.

## Test Safety

Automated recovery remains disabled during normal testing.

Tests must not restart real infrastructure unless explicitly
executed as controlled operational failure simulations.

Integration tests should use isolated test records and
clean up their temporary data.

A dedicated disposable database is recommended for CI.

## Limitations

Automated tests do not replace real infrastructure failure
testing, browser compatibility testing or security reviews.

The test suite and security scanners establish a measurable
engineering baseline rather than a guarantee of reliability
under every production workload.

## Concurrent Incident Acknowledgement

The integration suite exercises concurrent acknowledgement
attempts against the same incident using independent database
sessions.

Scenarios include two, four and eight concurrent workers.

The expected outcome is one successful acknowledgement,
conflicts for competing attempts and one acknowledgement
audit record.

The test verifies transaction-level consistency for this
specific operation. It does not establish system-wide
concurrency guarantees.

## Request Correlation Boundaries

Request identifier tests cover:

- Minimum and maximum supported identifier lengths.
- Invalid whitespace and control characters.
- Unsupported punctuation and Unicode characters.
- Compatibility with existing request identifiers.
- Concurrent generation of 1,000 correlation identifiers.

## Authorization Boundaries

Authorization tests verify that missing or invalid
principals are rejected, viewers cannot perform operator
operations and valid operators receive access.

## Logging Boundaries

Logging tests verify JSON serialization, credential
redaction and preservation of operational context.

Redaction tests cover selected known credential formats.
They do not establish that every possible secret format
will be detected.

## Engineering Reports

The following commands consolidate measured results:

    python -m scripts.test_summary
    python -m scripts.coverage_summary
    python -m scripts.project_metrics

The generated project metrics report includes test counts,
coverage, API inventory, static security findings and
dependency vulnerability findings.

Reports describe the environment and execution in which
they were generated. They should be regenerated after
dependency or source code changes.

## Quality Acceptance Criteria

The automated quality gate requires:

- Passing dependency consistency checks.
- Passing lint and formatting checks.
- Passing static application type checks.
- Passing regression tests.
- Meeting the configured coverage threshold.
- Passing the configured static security gate.
- Passing the dependency vulnerability audit.

Unresolved findings must be reviewed before release.
