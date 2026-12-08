from dataclasses import dataclass
from datetime import datetime

ALLOWED_RECOVERY_UNITS = frozenset(
    {
        "nginx.service",
    }
)

RECOVERABLE_STATUSES = frozenset(
    {
        "inactive",
        "failed",
        "degraded",
    }
)


@dataclass(frozen=True)
class RecoveryDecision:
    allowed: bool
    reason: str


def evaluate_recovery_policy(
    *,
    globally_enabled: bool,
    service_enabled: bool,
    auto_recover: bool,
    unit_name: str,
    service_status: str,
    attempt_count: int,
    max_attempts: int,
    cooldown_seconds: int,
    last_attempt_at: datetime | None,
    attempt_in_progress: bool,
    now: datetime,
) -> RecoveryDecision:
    if not globally_enabled:
        return RecoveryDecision(
            False,
            "global_recovery_disabled",
        )

    if not service_enabled:
        return RecoveryDecision(
            False,
            "service_disabled",
        )

    if not auto_recover:
        return RecoveryDecision(
            False,
            "service_recovery_disabled",
        )

    if unit_name not in ALLOWED_RECOVERY_UNITS:
        return RecoveryDecision(
            False,
            "unit_not_allowlisted",
        )

    if service_status not in RECOVERABLE_STATUSES:
        return RecoveryDecision(
            False,
            "service_not_recoverable",
        )

    if attempt_in_progress:
        return RecoveryDecision(
            False,
            "attempt_in_progress",
        )

    if attempt_count >= max_attempts:
        return RecoveryDecision(
            False,
            "attempt_limit_reached",
        )

    if last_attempt_at is not None:
        elapsed = (now - last_attempt_at).total_seconds()

        if elapsed < cooldown_seconds:
            return RecoveryDecision(
                False,
                "cooldown_active",
            )

    return RecoveryDecision(
        True,
        "recovery_allowed",
    )
