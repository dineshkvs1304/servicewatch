from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.schemas.metrics import MetricRecord


class HostRecord(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    hostname: str
    address: str
    operating_system: str
    enabled: bool
    created_at: datetime


class HostInventoryItem(HostRecord):
    service_count: int
    enabled_service_count: int


class StatusCount(BaseModel):
    status: str
    count: int


class InfrastructureOverview(BaseModel):
    generated_at: datetime
    total_hosts: int
    enabled_hosts: int
    total_services: int
    monitored_services: int
    service_statuses: list[StatusCount]
    active_incidents: int
    total_incidents: int
    recovery_attempts: int
    recovery_statuses: list[StatusCount]
    total_deployments: int
    deployment_statuses: list[StatusCount]
    stored_metrics: int
    stored_health_checks: int
    latest_metrics: list[MetricRecord]


class ServiceAvailability(BaseModel):
    service_id: int
    service_name: str
    enabled: bool
    check_type: str
    window_hours: int
    total_checks: int
    successful_checks: int
    failed_checks: int
    availability_percent: float | None
    last_checked_at: datetime | None


class AvailabilityReport(BaseModel):
    generated_at: datetime
    window_start: datetime
    window_hours: int
    services: list[ServiceAvailability]


class MetricTrendPoint(BaseModel):
    recorded_at: datetime
    cpu_percent: float
    memory_percent: float
    disk_percent: float
    load_average: float


class MetricTrend(BaseModel):
    host_id: int
    window_hours: int
    total_records: int
    returned_records: int
    average_cpu_percent: float | None
    peak_cpu_percent: float | None
    average_memory_percent: float | None
    peak_memory_percent: float | None
    average_disk_percent: float | None
    points: list[MetricTrendPoint]


class TimelineEvent(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    actor: str
    action: str
    resource_type: str
    resource_id: str | None
    outcome: str
    created_at: datetime


class TimelinePage(BaseModel):
    total: int
    limit: int
    offset: int
    has_more: bool
    items: list[TimelineEvent]


class HealthHistoryItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    service_id: int
    check_type: str
    success: bool
    latency_ms: float | None
    message: str | None
    checked_at: datetime


class HealthHistoryPage(BaseModel):
    total: int
    limit: int
    offset: int
    has_more: bool
    items: list[HealthHistoryItem]
