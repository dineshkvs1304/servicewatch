import base64
import binascii
import logging
from collections.abc import Awaitable, Callable

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from app.core.security import Principal, authenticate, can_modify
from app.core.security_config import get_security_settings

logger = logging.getLogger("servicewatch.security")

PUBLIC_PATHS = frozenset(
    {
        "/",
        "/health",
        "/ready",
    }
)

SAFE_METHODS = frozenset(
    {
        "GET",
        "HEAD",
        "OPTIONS",
    }
)

TRUSTED_ORIGINS = frozenset(
    {
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    }
)


def parse_basic_credentials(
    authorization: str | None,
) -> tuple[str, str] | None:
    if not authorization or len(authorization) > 4096:
        return None

    scheme, separator, token = authorization.partition(" ")

    if scheme.lower() != "basic" or not separator:
        return None

    try:
        decoded = base64.b64decode(
            token,
            validate=True,
        ).decode("utf-8")

        username, separator, password = decoded.partition(":")

        if not separator or not username:
            return None

        return username, password

    except (ValueError, UnicodeDecodeError, binascii.Error):
        return None


def authentication_required() -> JSONResponse:
    return JSONResponse(
        status_code=401,
        content={"detail": "Authentication required"},
        headers={
            "WWW-Authenticate": ('Basic realm="ServiceWatch", charset="UTF-8"'),
        },
    )


def apply_security_headers(response: Response) -> Response:
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"

    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"

    return response


def finalize_response(
    request: Request,
    response: Response,
) -> Response:
    if request.url.path not in PUBLIC_PATHS:
        response.headers["Cache-Control"] = "no-store"

    if request.url.path == "/dashboard":
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self'; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; "
            "connect-src 'self'; "
            "object-src 'none'; "
            "base-uri 'self'; "
            "frame-ancestors 'none'; "
            "form-action 'self'"
        )

    return apply_security_headers(response)


def valid_modification_request(request: Request) -> bool:
    origin = request.headers.get("Origin")
    fetch_site = request.headers.get("Sec-Fetch-Site")

    if origin is not None and origin not in TRUSTED_ORIGINS:
        return False

    if fetch_site in {"cross-site", "same-site"}:
        return False

    content_type = (
        request.headers.get(
            "Content-Type",
            "",
        )
        .partition(";")[0]
        .strip()
        .lower()
    )

    return content_type == "application/json"


async def security_middleware(
    request: Request,
    call_next: Callable[[Request], Awaitable[Response]],
) -> Response:
    settings = get_security_settings()

    if request.url.path in PUBLIC_PATHS:
        return finalize_response(
            request,
            await call_next(request),
        )

    if not settings.enabled:
        request.state.principal = Principal(
            username="local-development",
            role="operator",
        )

        return finalize_response(
            request,
            await call_next(request),
        )

    credentials = parse_basic_credentials(request.headers.get("Authorization"))

    if credentials is None:
        return finalize_response(
            request,
            authentication_required(),
        )

    principal = await run_in_threadpool(
        authenticate,
        credentials[0],
        credentials[1],
        settings,
    )

    if principal is None:
        logger.warning("Authentication failed")

        return finalize_response(
            request,
            authentication_required(),
        )

    request.state.principal = principal

    if request.method not in SAFE_METHODS:
        if not can_modify(principal):
            logger.warning(
                "Authorization denied | actor=%s method=%s",
                principal.username,
                request.method,
            )

            return finalize_response(
                request,
                JSONResponse(
                    status_code=403,
                    content={"detail": "Operator access required"},
                ),
            )

        if not valid_modification_request(request):
            logger.warning(
                "Modification request rejected | actor=%s",
                principal.username,
            )

            return finalize_response(
                request,
                JSONResponse(
                    status_code=403,
                    content={"detail": "Invalid modification request"},
                ),
            )

    return finalize_response(
        request,
        await call_next(request),
    )
