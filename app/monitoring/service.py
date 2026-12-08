import re
import subprocess
import time
from datetime import UTC, datetime

from app.schemas.services import (
    ServiceLogs,
    ServiceSnapshot,
    ServiceStatus,
)

UNIT_PATTERN = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.@-]*\.service")

PROPERTIES = (
    "Id",
    "LoadState",
    "ActiveState",
    "SubState",
    "MainPID",
    "NRestarts",
    "ExecMainStatus",
    "Result",
)


def validate_unit_name(unit_name: str) -> None:
    if UNIT_PATTERN.fullmatch(unit_name) is None:
        raise ValueError("Invalid systemd service unit name")


def parse_properties(output: str) -> dict[str, str]:
    properties: dict[str, str] = {}

    for line in output.splitlines():
        key, separator, value = line.partition("=")

        if separator:
            properties[key] = value.strip()

    return properties


def parse_integer(value: str | None) -> int | None:
    if value is None:
        return None

    try:
        return int(value)
    except ValueError:
        return None


def classify_service(
    load_state: str,
    active_state: str,
    sub_state: str,
) -> ServiceStatus:
    if load_state != "loaded":
        return "unknown"

    if active_state == "failed":
        return "failed"

    if active_state == "inactive":
        return "inactive"

    if active_state == "active":
        if sub_state in {"running", "exited", "listening"}:
            return "healthy"

        return "degraded"

    if active_state in {
        "activating",
        "deactivating",
        "reloading",
    }:
        return "degraded"

    return "unknown"


class ServiceMonitor:
    def __init__(self, timeout: int = 5) -> None:
        self.timeout = timeout

    def inspect(self, unit_name: str) -> ServiceSnapshot:
        validate_unit_name(unit_name)

        started = time.monotonic()

        command = [
            "systemctl",
            "show",
            "--no-pager",
            f"--property={','.join(PROPERTIES)}",
            unit_name,
        ]

        try:
            completed = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=self.timeout,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return self._unavailable(
                unit_name,
                started,
                "Systemd inspection timed out",
            )
        except OSError as exc:
            return self._unavailable(
                unit_name,
                started,
                f"Unable to execute systemctl: {exc}",
            )

        if completed.returncode != 0:
            return self._unavailable(
                unit_name,
                started,
                completed.stderr.strip() or "Systemd inspection failed",
            )

        properties = parse_properties(completed.stdout)

        load_state = properties.get("LoadState", "unknown")
        active_state = properties.get("ActiveState", "unknown")
        sub_state = properties.get("SubState", "unknown")

        status = classify_service(
            load_state,
            active_state,
            sub_state,
        )

        return ServiceSnapshot(
            unit_name=unit_name,
            load_state=load_state,
            active_state=active_state,
            sub_state=sub_state,
            main_pid=parse_integer(properties.get("MainPID")) or 0,
            restart_count=parse_integer(properties.get("NRestarts")) or 0,
            exit_code=parse_integer(properties.get("ExecMainStatus")),
            result=properties.get("Result", "unknown"),
            status=status,
            latency_ms=round(
                (time.monotonic() - started) * 1000,
                2,
            ),
            message=f"{unit_name}: {active_state}/{sub_state}",
            checked_at=datetime.now(UTC),
        )

    def _unavailable(
        self,
        unit_name: str,
        started: float,
        message: str,
    ) -> ServiceSnapshot:
        return ServiceSnapshot(
            unit_name=unit_name,
            load_state="unknown",
            active_state="unknown",
            sub_state="unknown",
            main_pid=0,
            restart_count=0,
            exit_code=None,
            result="unknown",
            status="unknown",
            latency_ms=round(
                (time.monotonic() - started) * 1000,
                2,
            ),
            message=message[:1000],
            checked_at=datetime.now(UTC),
        )

    def read_logs(
        self,
        unit_name: str,
        limit: int = 20,
    ) -> ServiceLogs:
        validate_unit_name(unit_name)

        if not 1 <= limit <= 100:
            raise ValueError("Log limit must be between 1 and 100")

        command = [
            "journalctl",
            "--quiet",
            "--no-pager",
            "--output=short-iso",
            "--unit",
            unit_name,
            "--lines",
            str(limit),
        ]

        try:
            completed = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=self.timeout,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            return ServiceLogs(
                unit_name=unit_name,
                available=False,
                entries=[],
                message=str(exc),
            )

        if completed.returncode != 0:
            return ServiceLogs(
                unit_name=unit_name,
                available=False,
                entries=[],
                message=completed.stderr.strip() or "Journal access unavailable",
            )

        entries = [line[:2000] for line in completed.stdout.splitlines() if line.strip()]

        return ServiceLogs(
            unit_name=unit_name,
            available=True,
            entries=entries,
            message=("Journal entries retrieved" if entries else "No visible journal entries"),
        )
