import socket

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.db.session import SessionLocal
from app.main import app
from app.models import Host, SystemMetric
from app.monitoring.system import SystemMonitor
from app.services.metrics_service import (
    get_latest_metric,
    get_metric_history,
    persist_snapshot,
)

pytestmark = pytest.mark.integration

client = TestClient(app)


def test_metric_persistence() -> None:
    with SessionLocal() as session:
        try:
            host = session.scalar(select(Host).where(Host.hostname == socket.gethostname()))

            assert host is not None

            snapshot = SystemMonitor().collect()

            metric = persist_snapshot(
                session=session,
                host_id=host.id,
                snapshot=snapshot,
            )

            assert metric.id is not None

            stored = session.get(SystemMetric, metric.id)

            assert stored is not None
            assert stored.host_id == host.id
            assert stored.cpu_percent == snapshot.cpu.utilization
        finally:
            session.rollback()


def test_latest_metric_query() -> None:
    with SessionLocal() as session:
        try:
            host = session.scalar(select(Host).where(Host.hostname == socket.gethostname()))

            assert host is not None

            metric = persist_snapshot(
                session,
                host.id,
                SystemMonitor().collect(),
            )

            latest = get_latest_metric(session, host.id)

            assert latest is not None
            assert latest.id == metric.id
        finally:
            session.rollback()


def test_metric_history_limit() -> None:
    with SessionLocal() as session:
        try:
            host = session.scalar(select(Host).where(Host.hostname == socket.gethostname()))

            assert host is not None

            for _ in range(3):
                persist_snapshot(
                    session,
                    host.id,
                    SystemMonitor().collect(),
                )

            history = get_metric_history(
                session,
                host.id,
                limit=2,
            )

            assert len(history) == 2
            assert history[0].recorded_at >= history[1].recorded_at
        finally:
            session.rollback()


def test_live_metrics_endpoint() -> None:
    response = client.get("/api/v1/metrics/live")

    assert response.status_code == 200

    payload = response.json()

    assert "cpu" in payload
    assert "memory" in payload
    assert "disk" in payload
    assert "network" in payload


def test_unknown_host_endpoint() -> None:
    response = client.get("/api/v1/metrics/999999/latest")

    assert response.status_code == 404


def test_invalid_history_limit() -> None:
    response = client.get("/api/v1/metrics/1/history?limit=0")

    assert response.status_code == 422
