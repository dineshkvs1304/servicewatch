from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "ServiceWatch"
    app_env: Literal[
        "development",
        "testing",
        "production",
    ] = "development"

    app_host: str = "127.0.0.1"
    app_port: int = Field(default=8000, ge=1, le=65535)

    database_url: SecretStr

    log_level: Literal[
        "DEBUG",
        "INFO",
        "WARNING",
        "ERROR",
    ] = "INFO"

    monitor_interval_seconds: int = Field(
        default=15,
        ge=5,
    )

    check_timeout_seconds: int = Field(
        default=5,
        ge=1,
        le=60,
    )

    incident_failure_threshold: int = Field(
        default=2,
        ge=1,
        le=10,
    )

    incident_resolution_threshold: int = Field(
        default=2,
        ge=1,
        le=10,
    )

    recovery_enabled: bool = False

    recovery_max_attempts: int = Field(
        default=3,
        ge=1,
        le=10,
    )

    recovery_cooldown_seconds: int = Field(
        default=60,
        ge=10,
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
