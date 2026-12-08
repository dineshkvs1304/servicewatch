import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

APP_DIRECTORY = Path(__file__).resolve().parents[2] / "app"


def test_dashboard_page() -> None:
    response = client.get("/dashboard")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "ServiceWatch" in response.text


def test_dashboard_cache_policy() -> None:
    response = client.get("/dashboard")

    assert response.headers["cache-control"] == "no-store"


@pytest.mark.parametrize(
    "section",
    [
        "overview",
        "services",
        "incidents",
        "recovery",
        "deployments",
        "timeline",
    ],
)
def test_dashboard_sections(section: str) -> None:
    response = client.get("/dashboard")

    assert f'id="page-{section}"' in response.text


@pytest.mark.parametrize(
    "path",
    [
        "/static/css/dashboard.css",
        "/static/js/dashboard.js",
        "/static/vendor/chart.umd.js",
    ],
)
def test_static_assets(path: str) -> None:
    response = client.get(path)

    assert response.status_code == 200
    assert len(response.content) > 0


def test_dashboard_asset_references() -> None:
    response = client.get("/dashboard")

    assert "/static/css/dashboard.css" in response.text
    assert "/static/js/dashboard.js" in response.text
    assert "/static/vendor/chart.umd.js" in response.text


def test_dashboard_ids_are_unique() -> None:
    response = client.get("/dashboard")

    ids = re.findall(
        r'\bid="([^"]+)"',
        response.text,
    )

    assert len(ids) == len(set(ids))


def test_dashboard_not_in_openapi() -> None:
    response = client.get("/openapi.json")

    assert "/dashboard" not in response.json()["paths"]


def test_dashboard_refresh_controls() -> None:
    response = client.get("/dashboard")

    assert 'id="auto-refresh"' in response.text
    assert 'id="refresh-button"' in response.text
    assert 'id="last-updated"' in response.text


def test_dashboard_uses_local_chart_library() -> None:
    response = client.get("/dashboard")

    assert "cdn.jsdelivr.net" not in response.text


def test_chart_library_license_exists() -> None:
    license_path = APP_DIRECTORY / "static" / "vendor" / "Chart.js-LICENSE.md"

    assert license_path.is_file()
    assert license_path.stat().st_size > 0


def test_missing_static_asset() -> None:
    response = client.get("/static/missing-file.js")

    assert response.status_code == 404


def test_original_root_endpoint() -> None:
    response = client.get("/")

    assert response.status_code == 200

    assert response.json() == {
        "name": "ServiceWatch",
        "version": "0.1.0",
    }
