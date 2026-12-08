import subprocess
from dataclasses import dataclass

from app.recovery.policy import ALLOWED_RECOVERY_UNITS


@dataclass(frozen=True)
class ExecutionResult:
    success: bool
    exit_code: int | None
    output: str
    error: str


class RecoveryExecutor:
    def __init__(
        self,
        timeout: int = 30,
    ) -> None:
        self.timeout = timeout

    def restart_service(
        self,
        unit_name: str,
    ) -> ExecutionResult:
        if unit_name not in ALLOWED_RECOVERY_UNITS:
            return ExecutionResult(
                success=False,
                exit_code=None,
                output="",
                error="Service unit is not allowlisted",
            )

        command = [
            "/usr/bin/sudo",
            "-n",
            "/usr/bin/systemctl",
            "restart",
            unit_name,
        ]

        try:
            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=self.timeout,
                check=False,
            )

            return ExecutionResult(
                success=result.returncode == 0,
                exit_code=result.returncode,
                output=result.stdout.strip()[:4000],
                error=result.stderr.strip()[:4000],
            )

        except subprocess.TimeoutExpired:
            return ExecutionResult(
                success=False,
                exit_code=None,
                output="",
                error="Recovery command timed out",
            )

        except OSError as exc:
            return ExecutionResult(
                success=False,
                exit_code=None,
                output="",
                error=str(exc)[:4000],
            )
