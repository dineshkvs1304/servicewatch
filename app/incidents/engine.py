from collections.abc import Sequence

from app.schemas.incidents import IncidentSeverity

ACTIVE_INCIDENT_STATES = (
    "open",
    "acknowledged",
    "recovering",
)

SEVERITY_RANK = {
    "medium": 1,
    "high": 2,
    "critical": 3,
}


def classify_severity(
    overall_status: str,
    service_name: str,
) -> IncidentSeverity:
    if overall_status in {"failed", "inactive"}:
        if service_name.lower() == "postgresql":
            return "critical"

        return "high"

    return "medium"


def consecutive_observations(
    observations: Sequence[bool],
    expected: bool,
) -> int:
    count = 0

    for observation in observations:
        if observation != expected:
            break

        count += 1

    return count


def should_open_incident(
    observations: Sequence[bool],
    threshold: int,
) -> bool:
    return (
        consecutive_observations(
            observations,
            expected=False,
        )
        >= threshold
    )


def should_resolve_incident(
    observations: Sequence[bool],
    threshold: int,
) -> bool:
    return (
        consecutive_observations(
            observations,
            expected=True,
        )
        >= threshold
    )


def should_escalate(
    current: str,
    proposed: str,
) -> bool:
    return SEVERITY_RANK.get(proposed, 0) > SEVERITY_RANK.get(current, 0)
