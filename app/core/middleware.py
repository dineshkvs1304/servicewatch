import logging
import re
import time
from collections.abc import Awaitable, Callable
from uuid import uuid4

from fastapi import Request, Response

from app.core.security import Principal

logger = logging.getLogger("servicewatch.api")

REQUEST_ID_PATTERN = re.compile(r"[A-Za-z0-9_.-]{1,64}")


def resolve_request_id(value: str | None) -> str:
    if value and REQUEST_ID_PATTERN.fullmatch(value):
        return value

    return uuid4().hex


def normalize_request_id(value: str | None) -> str:
    return resolve_request_id(value)


async def request_context_middleware(
    request: Request,
    call_next: Callable[[Request], Awaitable[Response]],
) -> Response:
    request_id = resolve_request_id(request.headers.get("X-Request-ID"))

    request.state.request_id = request_id

    started = time.perf_counter()
    status_code = 500

    try:
        response = await call_next(request)

        status_code = response.status_code

        duration_ms = round(
            (time.perf_counter() - started) * 1000,
            2,
        )

        response.headers["X-Request-ID"] = request_id

        response.headers["X-Response-Time-Ms"] = f"{duration_ms:.2f}"

        return response

    finally:
        duration_ms = round(
            (time.perf_counter() - started) * 1000,
            2,
        )

        principal = getattr(
            request.state,
            "principal",
            None,
        )

        actor = principal.username if isinstance(principal, Principal) else "anonymous"

        logger.info(
            "HTTP request completed",
            extra={
                "request_id": request_id,
                "actor": actor,
                "method": request.method,
                "path": request.url.path,
                "status_code": status_code,
                "duration_ms": duration_ms,
            },
        )
