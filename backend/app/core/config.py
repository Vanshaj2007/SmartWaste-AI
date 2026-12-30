from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    APP_NAME: str = "SmartWaste AI API"
    APP_VERSION: str = "1.0.0"
    API_PREFIX: str = "/api"

    DATABASE_URL: str = (
        "postgresql+psycopg://smartwaste:smartwaste_dev@localhost:5432/smartwaste_db"
    )
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"
    LOG_LEVEL: str = "INFO"

    MODEL_ARTIFACT_DIR: str = "app/ml/artifacts"
    MODEL_FILENAME: str = "fill_time_rf_model.joblib"
    MODEL_METADATA_FILENAME: str = "model_metadata.json"

    OSRM_ENABLED: bool = False
    OSRM_BASE_URL: str = ""
    OSRM_TIMEOUT_SECONDS: float = 5.0

    DEFAULT_TRAVEL_SPEED_KMH: float = 25.0
    DEFAULT_SERVICE_TIME_MINUTES: float = 4.0
    USING_SIMULATED_DATA: bool = True

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins_list(self) -> List[str]:
        return [
            origin.strip()
            for origin in self.CORS_ORIGINS.split(",")
            if origin.strip()
        ]


@lru_cache
def get_settings() -> Settings:
    return Settings()
