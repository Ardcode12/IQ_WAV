from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    # Database
    database_url: str = "postgresql+asyncpg://iqwave:iqwave_secret@localhost:5432/iqwave"
    database_sync_url: str = "postgresql://iqwave:iqwave_secret@localhost:5432/iqwave"

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # Auth
    jwt_secret: str = "supersecretjwtkey_changeme_in_production"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 10080  # 7 days

    # Storage
    upload_dir: str = "./uploads"

    # CORS
    cors_origins: str = "http://localhost:5173,http://localhost:3000"

    # Machine learning (V3 modulation classifier — inference only)
    ml_enabled: bool = True
    ml_model_path: str = str(PROJECT_ROOT / "backend" / "model" / "best_modulation_model_v3.pth")
    ml_device: str = "cpu"
    ml_window: int = 128
    ml_hop: int = 64
    ml_conf_high: float = 0.70
    ml_conf_low: float = 0.50

    # Run detection inline in the API request instead of via Celery (dev mode)
    sync_analysis: bool = False

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",")]

    model_config = SettingsConfigDict(
        env_file=(PROJECT_ROOT / ".env", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
