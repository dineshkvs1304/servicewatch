from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class CPUStats(BaseModel):
    utilization: float = Field(ge=0, le=100)
    logical_cores: int
    physical_cores: int | None
    frequency_mhz: float | None
    load_1m: float
    load_5m: float
    load_15m: float


class MemoryStats(BaseModel):
    total_bytes: int
    available_bytes: int
    used_bytes: int
    utilization: float = Field(ge=0, le=100)
    swap_total_bytes: int
    swap_used_bytes: int


class DiskStats(BaseModel):
    mountpoint: str
    total_bytes: int
    used_bytes: int
    free_bytes: int
    utilization: float = Field(ge=0, le=100)


class NetworkStats(BaseModel):
    bytes_sent: int
    bytes_received: int
    packets_sent: int
    packets_received: int
    errors_in: int
    errors_out: int
    dropped_in: int
    dropped_out: int


class ProcessStats(BaseModel):
    pid: int
    name: str
    cpu_percent: float
    memory_percent: float
    status: str


class SystemSnapshot(BaseModel):
    hostname: str
    operating_system: str
    kernel_version: str
    boot_time: datetime
    uptime_seconds: float
    process_count: int
    cpu: CPUStats
    memory: MemoryStats
    disk: DiskStats
    network: NetworkStats
    top_processes: list[ProcessStats]
    collected_at: datetime


class MetricRecord(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    host_id: int
    cpu_percent: float
    memory_percent: float
    disk_percent: float
    load_average: float
    uptime_seconds: float
    recorded_at: datetime
