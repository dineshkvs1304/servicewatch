import json
import logging

from app.core.logging import (
    JsonFormatter,
    redact_sensitive_information,
)


def test_multiple_credentials_redacted() -> None:
    source = "password=private-password token=private-token api_key=private-key"

    result = redact_sensitive_information(source)

    assert "private-password" not in result
    assert "private-token" not in result
    assert "private-key" not in result


def test_case_insensitive_redaction() -> None:
    source = "PASSWORD=private-password"

    result = redact_sensitive_information(source)

    assert "private-password" not in result


def test_database_connection_redaction() -> None:
    source = "postgresql+psycopg://private-user:private-password@127.0.0.1:5432/servicewatch"

    result = redact_sensitive_information(source)

    assert "private-user" not in result
    assert "private-password" not in result
    assert "127.0.0.1:5432/servicewatch" in result


def test_log_message_remains_valid_json() -> None:
    record = logging.LogRecord(
        name="servicewatch.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg='Message with "quotes" and newline\n',
        args=(),
        exc_info=None,
    )

    formatted = JsonFormatter().format(record)

    result = json.loads(formatted)

    assert result["level"] == "INFO"
    assert result["logger"] == "servicewatch.test"
    assert "quotes" in result["message"]


def test_empty_message_supported() -> None:
    record = logging.LogRecord(
        name="servicewatch.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="",
        args=(),
        exc_info=None,
    )

    result = json.loads(JsonFormatter().format(record))

    assert result["message"] == ""


def test_redaction_preserves_operational_context() -> None:
    source = "service=nginx.service status=failed password=private-password"

    result = redact_sensitive_information(source)

    assert "service=nginx.service" in result
    assert "status=failed" in result
    assert "private-password" not in result
