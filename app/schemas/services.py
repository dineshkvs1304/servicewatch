from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

ServiceStatus = Literal[
    "healthy",
    "inactive",
    "failed",
    "degraded",
    "unknown",
]


class ServiceSnapshot(BaseModel):
    unit_name: str
    load_state: str
    active_state: str
    sub_state: str
    main_pid: int
    restart_count: int
    exit_code: int | None
    result: str
    status: ServiceStatus
    latency_ms: float
    message: str
    checked_at: datetime


class ServiceRecord(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    host_id: int
    name: str
    unit_name: str
    check_type: str
    target: str | None
    port: int | None
    enabled: bool
    auto_recover: bool
    status: str
    created_at: datetime
    updated_at: datetime


class HealthCheckRecord(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    service_id: int
    check_type: str
    success: bool
    latency_ms: float | None
    message: str | None
    checked_at: datetime


class ServiceLogs(BaseModel):
    unit_name: str
    available: bool
    entries: list[str]
    message: str
