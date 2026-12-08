from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

IncidentStatus = Literal[
    "open",
    "acknowledged",
    "recovering",
    "resolved",
]

IncidentSeverity = Literal[
    "critical",
    "high",
    "medium",
]


class IncidentRecord(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    service_id: int
    title: str
    description: str
    severity: str
    status: str
    failure_count: int
    detected_at: datetime
    acknowledged_at: datetime | None
    resolved_at: datetime | None
    resolution: str | None


class AcknowledgeIncidentRequest(BaseModel):
    actor: str = Field(
        default="local-operator",
        min_length=1,
        max_length=100,
        deprecated=True,
        description=(
            "Legacy compatibility field. Audit identity is derived from the authenticated account."
        ),
    )


class IncidentStatistics(BaseModel):
    total_incidents: int
    active_incidents: int
    resolved_incidents: int
    critical_incidents: int
    high_incidents: int
    medium_incidents: int
    mttr_seconds: float | None
    mean_observed_detection_delay_seconds: float | None


class IncidentAuditRecord(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    actor: str
    action: str
    resource_type: str
    resource_id: str | None
    outcome: str
    details: dict[str, object]
    created_at: datetime
