import pytest
from sqlalchemy import inspect, text

from app.db.session import engine

pytestmark = pytest.mark.integration

EXPECTED_TABLES = {
    "hosts",
    "services",
    "system_metrics",
    "health_checks",
    "incidents",
    "recovery_attempts",
    "deployments",
    "audit_logs",
    "alembic_version",
}


def test_database_connection() -> None:
    with engine.connect() as connection:
        result = connection.execute(text("SELECT 1"))
        assert result.scalar_one() == 1


def test_database_schema() -> None:
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())

    assert EXPECTED_TABLES.issubset(tables)


def test_active_incident_unique_index() -> None:
    inspector = inspect(engine)
    indexes = inspector.get_indexes("incidents")

    assert any(
        index["name"] == "uq_incidents_active_service" and index["unique"] for index in indexes
    )
