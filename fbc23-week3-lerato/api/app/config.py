"""Application configuration.

Every setting that changes between machines comes from an environment variable
(twelve-factor "config"). In Docker, docker-compose.yml passes the values in from
the project's .env file. Nothing secret has a default here, so a missing value
stops the API at startup instead of failing later on the first request.
"""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Field names map to environment variables case-insensitively:
    # database_url <- DATABASE_URL, jwt_secret <- JWT_SECRET, and so on.
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    jwt_secret: str = Field(min_length=32)
    jwt_algorithm: str = "HS256"
    jwt_expires_minutes: int = Field(default=60, gt=0)
    log_level: str = "INFO"


@lru_cache
def get_settings() -> Settings:
    """Read the environment once and reuse the same Settings object afterwards."""
    return Settings()  # type: ignore[call-arg]  (values come from the environment)
