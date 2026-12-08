import os
import platform
import socket
import time
from datetime import UTC, datetime

import psutil

from app.schemas.metrics import (
    CPUStats,
    DiskStats,
    MemoryStats,
    NetworkStats,
    ProcessStats,
    SystemSnapshot,
)


class SystemMonitor:
    def __init__(self, mountpoint: str = "/") -> None:
        self.mountpoint = mountpoint

    def collect_cpu(self) -> CPUStats:
        frequency = psutil.cpu_freq()
        load_1m, load_5m, load_15m = os.getloadavg()

        return CPUStats(
            utilization=psutil.cpu_percent(interval=0.2),
            logical_cores=psutil.cpu_count(logical=True) or 1,
            physical_cores=psutil.cpu_count(logical=False),
            frequency_mhz=(round(frequency.current, 2) if frequency is not None else None),
            load_1m=round(load_1m, 2),
            load_5m=round(load_5m, 2),
            load_15m=round(load_15m, 2),
        )

    def collect_memory(self) -> MemoryStats:
        memory = psutil.virtual_memory()
        swap = psutil.swap_memory()

        return MemoryStats(
            total_bytes=memory.total,
            available_bytes=memory.available,
            used_bytes=memory.used,
            utilization=memory.percent,
            swap_total_bytes=swap.total,
            swap_used_bytes=swap.used,
        )

    def collect_disk(self) -> DiskStats:
        disk = psutil.disk_usage(self.mountpoint)

        return DiskStats(
            mountpoint=self.mountpoint,
            total_bytes=disk.total,
            used_bytes=disk.used,
            free_bytes=disk.free,
            utilization=disk.percent,
        )

    def collect_network(self) -> NetworkStats:
        counters = psutil.net_io_counters()

        if counters is None:
            raise RuntimeError("Network counters are unavailable")

        return NetworkStats(
            bytes_sent=counters.bytes_sent,
            bytes_received=counters.bytes_recv,
            packets_sent=counters.packets_sent,
            packets_received=counters.packets_recv,
            errors_in=counters.errin,
            errors_out=counters.errout,
            dropped_in=counters.dropin,
            dropped_out=counters.dropout,
        )

    def collect_processes(
        self,
        limit: int = 5,
    ) -> list[ProcessStats]:
        candidates: list[psutil.Process] = []

        for process in psutil.process_iter():
            try:
                process.cpu_percent(interval=None)
                candidates.append(process)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue

        time.sleep(0.2)

        processes: list[ProcessStats] = []

        for process in candidates:
            try:
                with process.oneshot():
                    processes.append(
                        ProcessStats(
                            pid=process.pid,
                            name=process.name(),
                            cpu_percent=process.cpu_percent(interval=None),
                            memory_percent=round(process.memory_percent(), 2),
                            status=process.status(),
                        )
                    )
            except (
                psutil.NoSuchProcess,
                psutil.AccessDenied,
                psutil.ZombieProcess,
            ):
                continue

        processes.sort(
            key=lambda item: item.cpu_percent,
            reverse=True,
        )

        return processes[:limit]

    def collect(self) -> SystemSnapshot:
        boot_timestamp = psutil.boot_time()

        return SystemSnapshot(
            hostname=socket.gethostname(),
            operating_system=platform.system(),
            kernel_version=platform.release(),
            boot_time=datetime.fromtimestamp(
                boot_timestamp,
                tz=UTC,
            ),
            uptime_seconds=round(
                max(0.0, time.time() - boot_timestamp),
                2,
            ),
            process_count=len(psutil.pids()),
            cpu=self.collect_cpu(),
            memory=self.collect_memory(),
            disk=self.collect_disk(),
            network=self.collect_network(),
            top_processes=self.collect_processes(),
            collected_at=datetime.now(UTC),
        )
