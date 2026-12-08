from datetime import datetime

from pydantic import BaseModel, ConfigDict


class DeploymentRecord(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    service_id: int
    version: str
    previous_version: str | None
    status: str
    artifact_path: str | None
    checksum: str | None
    output: str | None
    started_at: datetime
    finished_at: datetime | None


class DeploymentStatistics(BaseModel):
    total_deployments: int
    successful_deployments: int
    failed_deployments: int
    rolled_back_deployments: int
    rollback_failed_deployments: int
    running_deployments: int
    success_rate_percent: float | None
    average_duration_seconds: float | None


class ActiveRelease(BaseModel):
    version: str | None
    healthy: bool
    message: str
