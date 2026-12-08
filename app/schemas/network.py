from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

NetworkCheckType = Literal["http", "tcp", "dns"]

FailureType = Literal[
    "timeout",
    "connection_refused",
    "connection_error",
    "dns_failure",
    "http_error",
    "invalid_target",
    "unsupported_check",
]


class NetworkCheckResult(BaseModel):
    check_type: NetworkCheckType
    target: str
    port: int | None = None
    success: bool
    latency_ms: float = Field(ge=0)
    status_code: int | None = None
    resolved_addresses: list[str] = Field(default_factory=list)
    failure_type: FailureType | None = None
    message: str
    checked_at: datetime


class CombinedServiceHealth(BaseModel):
    service_id: int
    service_name: str
    systemd_status: str
    network: NetworkCheckResult | None
    overall_status: str
    checked_at: datetime
