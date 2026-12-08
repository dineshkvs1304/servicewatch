import subprocess
from unittest.mock import patch

import pytest

from app.monitoring.service import (
    ServiceMonitor,
    classify_service,
    parse_integer,
    parse_properties,
    validate_unit_name,
)

HEALTHY_OUTPUT = """
Id=nginx.service
LoadState=loaded
ActiveState=active
SubState=running
MainPID=1234
NRestarts=2
ExecMainStatus=0
Result=success
"""


def test_parse_properties() -> None:
    properties = parse_properties(HEALTHY_OUTPUT)

    assert properties["ActiveState"] == "active"
    assert properties["MainPID"] == "1234"


def test_parse_integer() -> None:
    assert parse_integer("1234") == 1234
    assert parse_integer("invalid") is None
    assert parse_integer(None) is None


@pytest.mark.parametrize(
    ("load_state", "active_state", "sub_state", "expected"),
    [
        ("loaded", "active", "running", "healthy"),
        ("loaded", "active", "exited", "healthy"),
        ("loaded", "inactive", "dead", "inactive"),
        ("loaded", "failed", "failed", "failed"),
        ("loaded", "activating", "start", "degraded"),
        ("not-found", "inactive", "dead", "unknown"),
        ("loaded", "active", "unknown", "degraded"),
    ],
)
def test_service_classification(
    load_state: str,
    active_state: str,
    sub_state: str,
    expected: str,
) -> None:
    assert (
        classify_service(
            load_state,
            active_state,
            sub_state,
        )
        == expected
    )


@pytest.mark.parametrize(
    "unit_name",
    [
        "nginx.service",
        "postgresql@16-main.service",
        "ssh.service",
    ],
)
def test_valid_service_unit(unit_name: str) -> None:
    validate_unit_name(unit_name)


@pytest.mark.parametrize(
    "unit_name",
    [
        "--help",
        "nginx.service; ls",
        "../nginx.service",
        "nginx",
        "",
    ],
)
def test_invalid_service_unit(unit_name: str) -> None:
    with pytest.raises(ValueError):
        validate_unit_name(unit_name)


def test_healthy_service_inspection() -> None:
    completed = subprocess.CompletedProcess(
        args=["systemctl"],
        returncode=0,
        stdout=HEALTHY_OUTPUT,
        stderr="",
    )

    with patch(
        "app.monitoring.service.subprocess.run",
        return_value=completed,
    ) as mocked_run:
        snapshot = ServiceMonitor().inspect("nginx.service")

    assert snapshot.status == "healthy"
    assert snapshot.main_pid == 1234
    assert snapshot.restart_count == 2
    assert snapshot.exit_code == 0

    command = mocked_run.call_args.args[0]

    assert command[0] == "systemctl"
    assert command[-1] == "nginx.service"


def test_inspection_timeout() -> None:
    with patch(
        "app.monitoring.service.subprocess.run",
        side_effect=subprocess.TimeoutExpired(
            cmd="systemctl",
            timeout=5,
        ),
    ):
        snapshot = ServiceMonitor().inspect("nginx.service")

    assert snapshot.status == "unknown"
    assert "timed out" in snapshot.message


def test_inspection_command_failure() -> None:
    completed = subprocess.CompletedProcess(
        args=["systemctl"],
        returncode=1,
        stdout="",
        stderr="Systemd unavailable",
    )

    with patch(
        "app.monitoring.service.subprocess.run",
        return_value=completed,
    ):
        snapshot = ServiceMonitor().inspect("nginx.service")

    assert snapshot.status == "unknown"
    assert snapshot.message == "Systemd unavailable"


def test_missing_systemctl() -> None:
    with patch(
        "app.monitoring.service.subprocess.run",
        side_effect=FileNotFoundError("systemctl"),
    ):
        snapshot = ServiceMonitor().inspect("nginx.service")

    assert snapshot.status == "unknown"


def test_journal_collection() -> None:
    completed = subprocess.CompletedProcess(
        args=["journalctl"],
        returncode=0,
        stdout="Service started\nService running\n",
        stderr="",
    )

    with patch(
        "app.monitoring.service.subprocess.run",
        return_value=completed,
    ):
        logs = ServiceMonitor().read_logs("nginx.service")

    assert logs.available is True
    assert len(logs.entries) == 2


def test_journal_permission_failure() -> None:
    completed = subprocess.CompletedProcess(
        args=["journalctl"],
        returncode=1,
        stdout="",
        stderr="Permission denied",
    )

    with patch(
        "app.monitoring.service.subprocess.run",
        return_value=completed,
    ):
        logs = ServiceMonitor().read_logs("nginx.service")

    assert logs.available is False
    assert logs.entries == []


def test_invalid_log_limit() -> None:
    with pytest.raises(ValueError):
        ServiceMonitor().read_logs(
            "nginx.service",
            limit=101,
        )
