from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes.dashboard import router as dashboard_router
from app.api.routes.deployments import router as deployments_router
from app.api.routes.incidents import router as incidents_router
from app.api.routes.metrics import router as metrics_router
from app.api.routes.network import router as network_router
from app.api.routes.operations import router as operations_router
from app.api.routes.recovery import router as recovery_router
from app.api.routes.services import router as services_router
from app.core.errors import register_error_handlers
from app.core.logging import configure_logging
from app.core.middleware import request_context_middleware
from app.core.security_middleware import security_middleware

APP_DIRECTORY = Path(__file__).resolve().parent

configure_logging()

app = FastAPI(
    title="ServiceWatch",
    description=(
        "Infrastructure monitoring, service recovery, "
        "incident management and deployment automation."
    ),
    version="0.1.0",
    openapi_tags=[
        {
            "name": "System Metrics",
            "description": "Live and historical infrastructure metrics.",
        },
        {
            "name": "Infrastructure Operations",
            "description": "Unified infrastructure overview and analytics.",
        },
        {
            "name": "Deployment Management",
            "description": "Release history and deployment verification.",
        },
    ],
)

app.middleware("http")(security_middleware)
app.middleware("http")(request_context_middleware)

register_error_handlers(app)

app.mount(
    "/static",
    StaticFiles(
        directory=str(APP_DIRECTORY / "static"),
    ),
    name="static",
)

app.include_router(metrics_router)
app.include_router(services_router)
app.include_router(network_router)
app.include_router(incidents_router)
app.include_router(recovery_router)
app.include_router(deployments_router)
app.include_router(operations_router)
app.include_router(dashboard_router)


@app.get("/")
def index() -> dict[str, str]:
    return {
        "name": "ServiceWatch",
        "version": "0.1.0",
    }


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/ready")
def readiness() -> JSONResponse:
    from app.db.session import check_database

    if not check_database():
        return JSONResponse(
            status_code=503,
            content={
                "status": "unavailable",
                "database": "disconnected",
            },
        )

    return JSONResponse(
        status_code=200,
        content={
            "status": "ready",
            "database": "connected",
        },
    )
