from datetime import datetime

from pydantic import BaseModel, ConfigDict


class RecoveryAttemptRecord(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    incident_id: int
    attempt_number: int
    action: str
    status: str
    exit_code: int | None
    output: str | None
    error: str | None
    started_at: datetime
    finished_at: datetime | None


class RecoveryPolicyRecord(BaseModel):
    service_id: int
    service_name: str
    unit_name: str
    globally_enabled: bool
    service_enabled: bool
    auto_recover: bool
    allowlisted: bool
    max_attempts: int
    cooldown_seconds: int


class RecoveryStatistics(BaseModel):
    total_attempts: int
    successful_attempts: int
    failed_attempts: int
    running_attempts: int
    pending_attempts: int
    success_rate_percent: float | None
    average_duration_seconds: float | None
