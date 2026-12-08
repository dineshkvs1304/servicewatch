import json
import logging
import os
import re
import sys
from datetime import UTC, datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path

from app.core.config import get_settings

LOG_DIRECTORY = Path(__file__).resolve().parents[2] / "logs"

MAX_LOG_BYTES = 5 * 1024 * 1024
LOG_BACKUP_COUNT = 5

REDACTION_PATTERNS = (
    (
        re.compile(
            r"(?i)(authorization\s*[:=]\s*)"
            r"(basic|bearer)\s+\S+"
        ),
        r"\1[REDACTED]",
    ),
    (
        re.compile(
            r"(?i)((?:password|secret|token|api_key)"
            r"\s*[:=]\s*)[^\s,;]+"
        ),
        r"\1[REDACTED]",
    ),
    (
        re.compile(
            r"(?i)(postgresql(?:\+psycopg)?://)"
            r"[^@\s]+@"
        ),
        r"\1[REDACTED]@",
    ),
)


def redact_sensitive_information(message: str) -> str:
    result = message

    for pattern, replacement in REDACTION_PATTERNS:
        result = pattern.sub(replacement, result)

    return result


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, object] = {
            "timestamp": datetime.fromtimestamp(
                record.created,
                tz=UTC,
            ).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": redact_sensitive_information(record.getMessage()),
            "process_id": record.process,
            "thread": record.threadName,
        }

        for field in (
            "request_id",
            "actor",
            "method",
            "path",
            "status_code",
            "duration_ms",
        ):
            value = getattr(record, field, None)

            if value is not None:
                if isinstance(value, str):
                    value = redact_sensitive_information(value)

                payload[field] = value

        if record.exc_info:
            payload["exception"] = redact_sensitive_information(
                self.formatException(record.exc_info)
            )

        return json.dumps(
            payload,
            ensure_ascii=False,
            default=str,
        )


def configure_logging() -> None:
    settings = get_settings()

    logger = logging.getLogger("servicewatch")
    logger.setLevel(settings.log_level)
    logger.propagate = False

    for handler in logger.handlers[:]:
        logger.removeHandler(handler)
        handler.close()

    formatter = JsonFormatter()

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)

    logger.addHandler(console_handler)

    LOG_DIRECTORY.mkdir(
        mode=0o700,
        parents=True,
        exist_ok=True,
    )

    LOG_DIRECTORY.chmod(0o700)

    # Separate process files avoid competing log rotations
    # between the API server and monitoring worker.
    log_path = LOG_DIRECTORY / (f"servicewatch-{os.getpid()}.log")

    log_path.touch(mode=0o600, exist_ok=True)
    log_path.chmod(0o600)

    file_handler = RotatingFileHandler(
        filename=log_path,
        maxBytes=MAX_LOG_BYTES,
        backupCount=LOG_BACKUP_COUNT,
        encoding="utf-8",
    )

    file_handler.setFormatter(formatter)

    logger.addHandler(file_handler)
