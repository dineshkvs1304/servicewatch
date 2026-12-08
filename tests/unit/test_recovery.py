import subprocess
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import pytest

from app.recovery.executor import RecoveryExecutor
from app.recovery.policy import evaluate_recovery_policy


def default_policy() -> dict:
    return {
        "globally_enabled": True,
        "service_enabled": True,
        "auto_recover": True,
        "unit_name": "nginx.service",
        "service_status": "inactive",
        "attempt_count": 0,
        "max_attempts": 3,
        "cooldown_seconds": 60,
        "last_attempt_at": None,
        "attempt_in_progress": False,
        "now": datetime.now(UTC),
    }


def test_recovery_allowed() -> None:
    decision = evaluate_recovery_policy(**default_policy())

    assert decision.allowed
    assert decision.reason == "recovery_allowed"


@pytest.mark.parametrize(
    ("field", "value", "reason"),
    [
        (
            "globally_enabled",
            False,
            "global_recovery_disabled",
        ),
        (
            "service_enabled",
            False,
            "service_disabled",
        ),
        (
            "auto_recover",
            False,
            "service_recovery_disabled",
        ),
        (
            "unit_name",
            "postgresql.service",
            "unit_not_allowlisted",
        ),
        (
            "unit_name",
            "ssh.service",
            "unit_not_allowlisted",
        ),
        (
            "service_status",
            "healthy",
            "service_not_recoverable",
        ),
        (
            "service_status",
            "unknown",
            "service_not_recoverable",
        ),
        (
            "attempt_count",
            3,
            "attempt_limit_reached",
        ),
        (
            "attempt_in_progress",
            True,
            "attempt_in_progress",
        ),
    ],
)
def test_policy_rejection(
    field: str,
    value: object,
    reason: str,
) -> None:
    policy = default_policy()
    policy[field] = value

    decision = evaluate_recovery_policy(**policy)

    assert not decision.allowed
    assert decision.reason == reason


def test_recovery_cooldown() -> None:
    policy = default_policy()

    policy["attempt_count"] = 1
    policy["last_attempt_at"] = policy["now"] - timedelta(seconds=30)

    decision = evaluate_recovery_policy(**policy)

    assert not decision.allowed
    assert decision.reason == "cooldown_active"


def test_recovery_after_cooldown() -> None:
    policy = default_policy()

    policy["attempt_count"] = 1
    policy["last_attempt_at"] = policy["now"] - timedelta(seconds=61)

    decision = evaluate_recovery_policy(**policy)

    assert decision.allowed


def test_executor_success() -> None:
    completed = subprocess.CompletedProcess(
        args=[],
        returncode=0,
        stdout="Restart completed",
        stderr="",
    )

    with patch(
        "app.recovery.executor.subprocess.run",
        return_value=completed,
    ) as command:
        result = RecoveryExecutor().restart_service("nginx.service")

    assert result.success
    assert result.exit_code == 0

    command.assert_called_once_with(
        [
            "/usr/bin/sudo",
            "-n",
            "/usr/bin/systemctl",
            "restart",
            "nginx.service",
        ],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )


def test_executor_command_failure() -> None:
    completed = subprocess.CompletedProcess(
        args=[],
        returncode=1,
        stdout="",
        stderr="Permission denied",
    )

    with patch(
        "app.recovery.executor.subprocess.run",
        return_value=completed,
    ):
        result = RecoveryExecutor().restart_service("nginx.service")

    assert not result.success
    assert result.exit_code == 1
    assert result.error == "Permission denied"


def test_executor_timeout() -> None:
    with patch(
        "app.recovery.executor.subprocess.run",
        side_effect=subprocess.TimeoutExpired(
            cmd="systemctl",
            timeout=30,
        ),
    ):
        result = RecoveryExecutor().restart_service("nginx.service")

    assert not result.success
    assert result.exit_code is None
    assert "timed out" in result.error


def test_executor_os_error() -> None:
    with patch(
        "app.recovery.executor.subprocess.run",
        side_effect=OSError("Command unavailable"),
    ):
        result = RecoveryExecutor().restart_service("nginx.service")

    assert not result.success
    assert "Command unavailable" in result.error


@pytest.mark.parametrize(
    "unit",
    [
        "postgresql.service",
        "ssh.service",
        "unknown.service",
        "nginx.service; echo invalid",
        "",
    ],
)
def test_executor_rejects_unapproved_units(
    unit: str,
) -> None:
    with patch("app.recovery.executor.subprocess.run") as command:
        result = RecoveryExecutor().restart_service(unit)

    assert not result.success
    command.assert_not_called()
