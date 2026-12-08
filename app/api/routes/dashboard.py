from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

APP_DIRECTORY = Path(__file__).resolve().parents[2]

templates = Jinja2Templates(
    directory=str(APP_DIRECTORY / "templates"),
)

router = APIRouter(
    tags=["Dashboard"],
)


@router.get(
    "/dashboard",
    response_class=HTMLResponse,
    include_in_schema=False,
)
def dashboard(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        request=request,
        name="dashboard.html",
        context={},
        headers={
            "Cache-Control": "no-store",
        },
    )
