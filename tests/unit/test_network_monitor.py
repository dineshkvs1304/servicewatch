import errno
from datetime import UTC, datetime
from unittest.mock import MagicMock, patch

import dns.exception
import dns.resolver
import httpx
import pytest

from app.monitoring.network import NetworkMonitor
from app.schemas.network import NetworkCheckResult
from app.services.network_service import evaluate_health


@pytest.mark.parametrize("status_code", [200, 204, 301])
def test_http_success(status_code: int) -> None:
    client = MagicMock()

    response = client.__enter__.return_value.stream.return_value.__enter__.return_value

    response.status_code = status_code

    with patch(
        "app.monitoring.network.httpx.Client",
        return_value=client,
    ):
        result = NetworkMonitor().check_http("http://127.0.0.1")

    assert result.success
    assert result.status_code == status_code


@pytest.mark.parametrize("status_code", [404, 500, 503])
def test_http_failure(status_code: int) -> None:
    client = MagicMock()

    response = client.__enter__.return_value.stream.return_value.__enter__.return_value

    response.status_code = status_code

    with patch(
        "app.monitoring.network.httpx.Client",
        return_value=client,
    ):
        result = NetworkMonitor().check_http("http://127.0.0.1")

    assert not result.success
    assert result.failure_type == "http_error"


def test_http_timeout() -> None:
    with patch(
        "app.monitoring.network.httpx.Client",
        side_effect=httpx.ConnectTimeout("timeout"),
    ):
        result = NetworkMonitor().check_http("http://127.0.0.1")

    assert not result.success
    assert result.failure_type == "timeout"


def test_http_connection_error() -> None:
    with patch(
        "app.monitoring.network.httpx.Client",
        side_effect=httpx.ConnectError("connection refused"),
    ):
        result = NetworkMonitor().check_http("http://127.0.0.1")

    assert not result.success
    assert result.failure_type == "connection_error"


@pytest.mark.parametrize(
    "target",
    [
        "ftp://127.0.0.1",
        "invalid-url",
        "http://192.168.1.1",
        "http://example.com",
        "http://user:password@127.0.0.1",
    ],
)
def test_invalid_http_target(target: str) -> None:
    result = NetworkMonitor().check_http(target)

    assert not result.success
    assert result.failure_type == "invalid_target"


def test_tcp_success() -> None:
    with patch("app.monitoring.network.socket.create_connection"):
        result = NetworkMonitor().check_tcp("127.0.0.1", 5432)

    assert result.success
    assert result.port == 5432


def test_tcp_connection_refused() -> None:
    with patch(
        "app.monitoring.network.socket.create_connection",
        side_effect=ConnectionRefusedError(
            errno.ECONNREFUSED,
            "Connection refused",
        ),
    ):
        result = NetworkMonitor().check_tcp("127.0.0.1", 5432)

    assert not result.success
    assert result.failure_type == "connection_refused"


def test_tcp_timeout() -> None:
    with patch(
        "app.monitoring.network.socket.create_connection",
        side_effect=TimeoutError(),
    ):
        result = NetworkMonitor().check_tcp("127.0.0.1", 5432)

    assert not result.success
    assert result.failure_type == "timeout"


@pytest.mark.parametrize("port", [0, -1, 65536])
def test_invalid_tcp_port(port: int) -> None:
    result = NetworkMonitor().check_tcp("127.0.0.1", port)

    assert not result.success
    assert result.failure_type == "invalid_target"


def test_remote_tcp_target_rejected() -> None:
    result = NetworkMonitor().check_tcp("192.168.1.1", 80)

    assert not result.success
    assert result.failure_type == "invalid_target"


def test_dns_success() -> None:
    record = MagicMock()
    record.to_text.return_value = "192.0.2.10"

    with patch("app.monitoring.network.dns.resolver.Resolver") as resolver:
        resolver.return_value.resolve.return_value = [record]

        result = NetworkMonitor().check_dns("example.com")

    assert result.success
    assert result.resolved_addresses == ["192.0.2.10"]


def test_dns_timeout() -> None:
    with patch("app.monitoring.network.dns.resolver.Resolver") as resolver:
        resolver.return_value.resolve.side_effect = dns.exception.Timeout()

        result = NetworkMonitor().check_dns("example.com")

    assert not result.success
    assert result.failure_type == "timeout"


def test_dns_nonexistent_domain() -> None:
    with patch("app.monitoring.network.dns.resolver.Resolver") as resolver:
        resolver.return_value.resolve.side_effect = dns.resolver.NXDOMAIN()

        result = NetworkMonitor().check_dns("missing.invalid")

    assert not result.success
    assert result.failure_type == "dns_failure"


@pytest.mark.parametrize(
    ("systemd", "network_success", "expected"),
    [
        ("healthy", True, "healthy"),
        ("healthy", False, "degraded"),
        ("inactive", True, "inactive"),
        ("inactive", False, "inactive"),
        ("failed", False, "failed"),
        ("unknown", True, "unknown"),
        ("degraded", True, "degraded"),
    ],
)
def test_combined_health(
    systemd: str,
    network_success: bool,
    expected: str,
) -> None:
    network = NetworkCheckResult(
        check_type="tcp",
        target="127.0.0.1",
        port=80,
        success=network_success,
        latency_ms=1.0,
        message="Test result",
        checked_at=datetime.now(UTC),
    )

    assert (
        evaluate_health(
            systemd,
            network,
        )
        == expected
    )


def test_missing_network_configuration() -> None:
    assert (
        evaluate_health(
            "healthy",
            None,
        )
        == "unknown"
    )
