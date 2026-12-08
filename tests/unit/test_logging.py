import json
import logging

import pytest

from app.core.logging import (
    JsonFormatter,
    redact_sensitive_information,
)


@pytest.mark.parametrize(
    "message,secret",
    [
        ("password=private-password", "private-password"),
        ("token=private-token", "private-token"),
        ("secret=private-secret", "private-secret"),
        ("api_key=private-key", "private-key"),
        (
            "Authorization: Basic abc123",
            "abc123",
        ),
        (
            "Authorization: Bearer abc456",
            "abc456",
        ),
        (
            "postgresql+psycopg://user:password@localhost/db",
            "user:password",
        ),
    ],
)
def test_sensitive_information_redaction(
    message: str,
    secret: str,
) -> None:
    result = redact_sensitive_information(message)

    assert secret not in result
    assert "[REDACTED]" in result


def test_normal_message_preserved() -> None:
    message = "Nginx health check completed"

    assert redact_sensitive_information(message) == message


def test_json_log_format() -> None:
    record = logging.LogRecord(
        name="servicewatch.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="Health check completed",
        args=(),
        exc_info=None,
    )

    payload = json.loads(JsonFormatter().format(record))

    assert payload["level"] == "INFO"
    assert payload["logger"] == "servicewatch.test"
    assert payload["message"] == "Health check completed"
    assert "timestamp" in payload
    assert "process_id" in payload


def test_request_context_in_json_logs() -> None:
    record = logging.LogRecord(
        name="servicewatch.api",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="HTTP request completed",
        args=(),
        exc_info=None,
    )

    record.request_id = "test-request-id"
    record.actor = "operator"
    record.method = "GET"
    record.status_code = 200
    record.duration_ms = 15.25

    payload = json.loads(JsonFormatter().format(record))

    assert payload["request_id"] == "test-request-id"
    assert payload["actor"] == "operator"
    assert payload["method"] == "GET"
    assert payload["status_code"] == 200
    assert payload["duration_ms"] == 15.25


def test_json_formatter_redacts_passwords() -> None:
    record = logging.LogRecord(
        name="servicewatch.test",
        level=logging.ERROR,
        pathname=__file__,
        lineno=1,
        msg="Connection failed password=private-password",
        args=(),
        exc_info=None,
    )

    payload = json.loads(JsonFormatter().format(record))

    assert "private-password" not in payload["message"]
    assert "[REDACTED]" in payload["message"]
