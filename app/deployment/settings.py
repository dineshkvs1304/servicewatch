from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class DeploymentSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="DEPLOYMENT_",
        extra="ignore",
    )

    root: Path = Path("/srv/servicewatch-demo")

    health_url: str = "http://127.0.0.1:8081/health.json"

    verification_attempts: int = Field(
        default=3,
        ge=1,
        le=10,
    )

    verification_interval_seconds: float = Field(
        default=2,
        ge=0,
        le=30,
    )

    timeout_seconds: float = Field(
        default=5,
        gt=0,
        le=30,
    )


@lru_cache
def get_deployment_settings() -> DeploymentSettings:
    return DeploymentSettings()
