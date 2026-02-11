"""
Application configuration.
"""

from typing import List
from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings."""

    # Application
    APP_NAME: str = "SynMax Weather"
    APP_VERSION: str = "0.1.0"
    DEBUG: bool = Field(default=False)

    # Server
    HOST: str = Field(default="0.0.0.0")
    PORT: int = Field(default=8000)

    # CORS
    ALLOWED_HOSTS: List[str] = Field(default=["http://localhost:3000", "http://127.0.0.1:3000", "http://localhost:8000"])

    # Database
    DATABASE_URL: str = Field(
        default="postgresql://weather:weather_dev@localhost:5432/weather",
    )

    # Redis
    REDIS_URL: str = Field(default="redis://localhost:6379/0")

    # Logging
    LOG_LEVEL: str = Field(default="INFO")

    # Cache
    CACHE_TTL: int = Field(default=3600)

    # External APIs
    NOAA_API_KEY: str = Field(default="")

    # GCS
    GCS_PROJECT: str = Field(default="weather-470315")
    GCS_BUCKET: str = Field(default="smx-weather-data")

    # Processing
    MAX_WORKERS: int = Field(default=4)

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
