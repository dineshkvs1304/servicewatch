from types import SimpleNamespace
from unittest.mock import patch

import psutil
import pytest

from app.monitoring.system import SystemMonitor


def test_cpu_collection() -> None:
    with (
        patch(
            "app.monitoring.system.psutil.cpu_percent",
            return_value=25.0,
        ),
        patch(
            "app.monitoring.system.psutil.cpu_count",
            return_value=8,
        ),
        patch(
            "app.monitoring.system.psutil.cpu_freq",
            return_value=None,
        ),
        patch(
            "app.monitoring.system.os.getloadavg",
            return_value=(0.5, 0.4, 0.3),
        ),
    ):
        result = SystemMonitor().collect_cpu()

    assert result.utilization == 25.0
    assert result.logical_cores == 8
    assert result.frequency_mhz is None
    assert result.load_1m == 0.5


def test_memory_collection() -> None:
    memory = SimpleNamespace(
        total=1000,
        available=750,
        used=250,
        percent=25.0,
    )

    swap = SimpleNamespace(
        total=500,
        used=0,
    )

    with (
        patch(
            "app.monitoring.system.psutil.virtual_memory",
            return_value=memory,
        ),
        patch(
            "app.monitoring.system.psutil.swap_memory",
            return_value=swap,
        ),
    ):
        result = SystemMonitor().collect_memory()

    assert result.total_bytes == 1000
    assert result.utilization == 25.0
    assert result.swap_used_bytes == 0


def test_disk_collection() -> None:
    disk = SimpleNamespace(
        total=1000,
        used=400,
        free=600,
        percent=40.0,
    )

    with patch(
        "app.monitoring.system.psutil.disk_usage",
        return_value=disk,
    ):
        result = SystemMonitor().collect_disk()

    assert result.mountpoint == "/"
    assert result.utilization == 40.0
    assert result.free_bytes == 600


def test_network_collection() -> None:
    counters = SimpleNamespace(
        bytes_sent=100,
        bytes_recv=200,
        packets_sent=10,
        packets_recv=20,
        errin=0,
        errout=0,
        dropin=0,
        dropout=0,
    )

    with patch(
        "app.monitoring.system.psutil.net_io_counters",
        return_value=counters,
    ):
        result = SystemMonitor().collect_network()

    assert result.bytes_sent == 100
    assert result.bytes_received == 200


def test_network_counters_unavailable() -> None:
    with (
        patch(
            "app.monitoring.system.psutil.net_io_counters",
            return_value=None,
        ),
        pytest.raises(RuntimeError, match="Network counters"),
    ):
        SystemMonitor().collect_network()


def test_process_disappears_during_collection() -> None:
    with (
        patch(
            "app.monitoring.system.psutil.process_iter",
            return_value=[SimpleNamespace(cpu_percent=lambda **kwargs: _raise_missing_process())],
        ),
        patch("app.monitoring.system.time.sleep"),
    ):
        result = SystemMonitor().collect_processes()

    assert result == []


def _raise_missing_process() -> None:
    raise psutil.NoSuchProcess(pid=999999)


def test_live_system_snapshot() -> None:
    snapshot = SystemMonitor().collect()

    assert snapshot.hostname
    assert snapshot.operating_system == "Linux"
    assert 0 <= snapshot.cpu.utilization <= 100
    assert 0 <= snapshot.memory.utilization <= 100
    assert 0 <= snapshot.disk.utilization <= 100
    assert snapshot.uptime_seconds >= 0
    assert snapshot.process_count > 0
    assert len(snapshot.top_processes) <= 5
