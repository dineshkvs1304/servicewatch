import errno
import ipaddress
import socket
import time
from datetime import UTC, datetime
from urllib.parse import urlsplit

import dns.exception
import dns.resolver
import httpx

from app.schemas.network import (
    FailureType,
    NetworkCheckResult,
    NetworkCheckType,
)


class NetworkMonitor:
    def __init__(self, timeout: int = 5) -> None:
        self.timeout = timeout

    def _result(
        self,
        check_type: NetworkCheckType,
        target: str,
        started: float,
        success: bool,
        message: str,
        port: int | None = None,
        status_code: int | None = None,
        failure_type: FailureType | None = None,
        addresses: list[str] | None = None,
    ) -> NetworkCheckResult:
        return NetworkCheckResult(
            check_type=check_type,
            target=target,
            port=port,
            success=success,
            latency_ms=round(
                (time.monotonic() - started) * 1000,
                2,
            ),
            status_code=status_code,
            failure_type=failure_type,
            resolved_addresses=addresses or [],
            message=message[:1000],
            checked_at=datetime.now(UTC),
        )

    def check_http(self, target: str) -> NetworkCheckResult:
        started = time.monotonic()

        try:
            parsed = urlsplit(target)

            if (
                parsed.scheme not in {"http", "https"}
                or parsed.hostname is None
                or parsed.username is not None
                or parsed.password is not None
            ):
                raise ValueError("Invalid HTTP target")

            address = ipaddress.ip_address(parsed.hostname)

            if not address.is_loopback:
                raise ValueError("Only loopback HTTP targets are permitted")

            with (
                httpx.Client(
                    timeout=self.timeout,
                    follow_redirects=False,
                    trust_env=False,
                ) as client,
                client.stream("GET", target) as response,
            ):
                status_code = response.status_code

            success = 200 <= status_code < 400

            return self._result(
                "http",
                target,
                started,
                success,
                f"HTTP status {status_code}",
                status_code=status_code,
                failure_type=(None if success else "http_error"),
            )

        except (ValueError, httpx.InvalidURL) as exc:
            return self._result(
                "http",
                target,
                started,
                False,
                str(exc),
                failure_type="invalid_target",
            )

        except httpx.TimeoutException:
            return self._result(
                "http",
                target,
                started,
                False,
                "HTTP request timed out",
                failure_type="timeout",
            )

        except httpx.RequestError as exc:
            return self._result(
                "http",
                target,
                started,
                False,
                str(exc),
                failure_type="connection_error",
            )

    def check_tcp(
        self,
        target: str,
        port: int,
    ) -> NetworkCheckResult:
        started = time.monotonic()

        try:
            address = ipaddress.ip_address(target)

            if not address.is_loopback:
                raise ValueError("Only loopback TCP targets are permitted")

            if not 1 <= port <= 65535:
                raise ValueError("Invalid TCP port")

            with socket.create_connection(
                (target, port),
                timeout=self.timeout,
            ):
                pass

            return self._result(
                "tcp",
                target,
                started,
                True,
                "TCP connection established",
                port=port,
            )

        except ValueError as exc:
            return self._result(
                "tcp",
                target,
                started,
                False,
                str(exc),
                port=port,
                failure_type="invalid_target",
            )

        except TimeoutError:
            return self._result(
                "tcp",
                target,
                started,
                False,
                "TCP connection timed out",
                port=port,
                failure_type="timeout",
            )

        except OSError as exc:
            failure: FailureType = (
                "connection_refused" if exc.errno == errno.ECONNREFUSED else "connection_error"
            )

            return self._result(
                "tcp",
                target,
                started,
                False,
                str(exc),
                port=port,
                failure_type=failure,
            )

    def check_dns(self, target: str) -> NetworkCheckResult:
        started = time.monotonic()

        if not target or len(target) > 253:
            return self._result(
                "dns",
                target,
                started,
                False,
                "Invalid DNS target",
                failure_type="invalid_target",
            )

        try:
            resolver = dns.resolver.Resolver()

            answers = resolver.resolve(
                target,
                "A",
                lifetime=self.timeout,
                search=False,
            )

            addresses = sorted({record.to_text() for record in answers})

            return self._result(
                "dns",
                target,
                started,
                bool(addresses),
                f"Resolved {len(addresses)} IPv4 addresses",
                addresses=addresses,
                failure_type=(None if addresses else "dns_failure"),
            )

        except dns.exception.Timeout:
            return self._result(
                "dns",
                target,
                started,
                False,
                "DNS resolution timed out",
                failure_type="timeout",
            )

        except (dns.exception.DNSException, ValueError) as exc:
            return self._result(
                "dns",
                target,
                started,
                False,
                str(exc),
                failure_type="dns_failure",
            )
