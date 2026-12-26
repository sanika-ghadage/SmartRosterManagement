from functools import lru_cache
from typing import List

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "Smart Roster Management System"
    environment: str = "development"
    api_prefix: str = "/api"

    # Production & local Docker default is PostgreSQL (never SQLite)
    database_url: str = "postgresql+psycopg://smartroster:smartroster@localhost:5432/smartroster"

    jwt_secret_key: str = "dev-only-insecure-secret-change-in-production-min-32-chars"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 720

    cors_origins: str = "http://localhost:3000,http://localhost:5173,http://127.0.0.1:5173"

    seed_demo_data: bool = True
    demo_admin_email: str = "admin@smartroster.app"
    demo_admin_password: str = "Admin@123"
    demo_ops_email: str = "ops@smartroster.app"
    demo_ops_password: str = "OpsManager@123"
    demo_pod_lead_email: str = "lead.aura@smartroster.app"
    demo_pod_lead_password: str = "PodLead@123"

    @field_validator("database_url", mode="before")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        """Normalize Render's postgres:// / postgresql:// URLs to SQLAlchemy psycopg3 dialect."""
        if not value:
            return value
        if value.startswith("postgres://"):
            return value.replace("postgres://", "postgresql+psycopg://", 1)
        if value.startswith("postgresql://") and "+psycopg" not in value:
            return value.replace("postgresql://", "postgresql+psycopg://", 1)
        return value

    @property
    def cors_origin_list(self) -> List[str]:
        origins = [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]
        return origins or ["http://localhost:5173"]

    @property
    def is_production(self) -> bool:
        return self.environment.lower() == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
