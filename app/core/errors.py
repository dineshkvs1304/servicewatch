import logging

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException

logger = logging.getLogger("servicewatch.api")


def request_headers(request: Request) -> dict[str, str]:
    request_id = getattr(
        request.state,
        "request_id",
        None,
    )

    if isinstance(request_id, str):
        return {"X-Request-ID": request_id}

    return {}


async def http_error_handler(
    request: Request,
    exc: Exception,
) -> JSONResponse:
    if not isinstance(exc, HTTPException):
        return await unexpected_error_handler(request, exc)

    headers = dict(exc.headers or {})
    headers.update(request_headers(request))

    return JSONResponse(
        status_code=exc.status_code,
        content={
            "detail": jsonable_encoder(exc.detail),
        },
        headers=headers,
    )


async def validation_error_handler(
    request: Request,
    exc: Exception,
) -> JSONResponse:
    if not isinstance(exc, RequestValidationError):
        return await unexpected_error_handler(request, exc)

    errors = [
        {
            "loc": list(error["loc"]),
            "msg": error["msg"],
            "type": error["type"],
        }
        for error in exc.errors()
    ]

    return JSONResponse(
        status_code=422,
        content={"detail": errors},
        headers=request_headers(request),
    )


async def database_error_handler(
    request: Request,
    exc: Exception,
) -> JSONResponse:
    if not isinstance(exc, SQLAlchemyError):
        return await unexpected_error_handler(request, exc)

    logger.error(
        "Database operation failed | request_id=%s error_type=%s",
        getattr(request.state, "request_id", "unknown"),
        type(exc).__name__,
    )

    return JSONResponse(
        status_code=503,
        content={
            "detail": "Database operation unavailable",
        },
        headers=request_headers(request),
    )


async def unexpected_error_handler(
    request: Request,
    exc: Exception,
) -> JSONResponse:
    return JSONResponse(
        status_code=500,
        content={
            "detail": "Internal server error",
        },
        headers=request_headers(request),
    )


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(
        HTTPException,
        http_error_handler,
    )

    app.add_exception_handler(
        RequestValidationError,
        validation_error_handler,
    )

    app.add_exception_handler(
        SQLAlchemyError,
        database_error_handler,
    )

    app.add_exception_handler(
        Exception,
        unexpected_error_handler,
    )
