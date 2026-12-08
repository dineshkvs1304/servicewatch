import pytest

from app.incidents.engine import (
    classify_severity,
    consecutive_observations,
    should_escalate,
    should_open_incident,
    should_resolve_incident,
)


@pytest.mark.parametrize(
    ("status", "service", "expected"),
    [
        ("failed", "PostgreSQL", "critical"),
        ("inactive", "PostgreSQL", "critical"),
        ("failed", "Nginx", "high"),
        ("inactive", "SSH", "high"),
        ("degraded", "Nginx", "medium"),
        ("unknown", "SSH", "medium"),
    ],
)
def test_severity_classification(
    status: str,
    service: str,
    expected: str,
) -> None:
    assert (
        classify_severity(
            status,
            service,
        )
        == expected
    )


@pytest.mark.parametrize(
    ("observations", "expected", "count"),
    [
        ([False, False, True], False, 2),
        ([True, True, False], True, 2),
        ([True, False], False, 0),
        ([False, True], True, 0),
        ([], True, 0),
    ],
)
def test_consecutive_observations(
    observations: list[bool],
    expected: bool,
    count: int,
) -> None:
    assert (
        consecutive_observations(
            observations,
            expected,
        )
        == count
    )


@pytest.mark.parametrize(
    ("observations", "expected"),
    [
        ([False], False),
        ([False, False], True),
        ([False, True, False], False),
        ([True, False, False], False),
        ([], False),
    ],
)
def test_incident_opening(
    observations: list[bool],
    expected: bool,
) -> None:
    assert (
        should_open_incident(
            observations,
            threshold=2,
        )
        is expected
    )


@pytest.mark.parametrize(
    ("observations", "expected"),
    [
        ([True], False),
        ([True, True], True),
        ([True, False, True], False),
        ([False, True, True], False),
        ([], False),
    ],
)
def test_incident_resolution(
    observations: list[bool],
    expected: bool,
) -> None:
    assert (
        should_resolve_incident(
            observations,
            threshold=2,
        )
        is expected
    )


@pytest.mark.parametrize(
    ("current", "proposed", "expected"),
    [
        ("medium", "high", True),
        ("high", "critical", True),
        ("critical", "medium", False),
        ("high", "high", False),
    ],
)
def test_severity_escalation(
    current: str,
    proposed: str,
    expected: bool,
) -> None:
    assert (
        should_escalate(
            current,
            proposed,
        )
        is expected
    )
