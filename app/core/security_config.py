from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class SecuritySettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_prefix="SECURITY_",
        extra="ignore",
    )

    enabled: bool = True

    operator_username: str = "operator"
    operator_password_hash: SecretStr = SecretStr("")

    viewer_username: str = "viewer"
    viewer_password_hash: SecretStr = SecretStr("")


@lru_cache
def get_security_settings() -> SecuritySettings:
    return SecuritySettings()
