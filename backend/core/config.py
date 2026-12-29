"""Application settings loaded from environment variables.

Secrets are strictly confined to the backend process and are never returned
in API responses or exposed through VITE_* frontend variables.
"""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(PROJECT_ROOT / ".env"), str(BACKEND_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "HIMSHIELD AI"
    app_version: str = "1.0.0"
    app_env: str = "development"
    backend_api_url: str = "http://localhost:8000"
    demo_mode: bool = True

    secret_key: str = Field(default="himshield-dev-secret-change-in-production-min32chars")
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 720  # 12 hours

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://localhost:8000"
    upload_dir: str = str(BACKEND_DIR / "uploads")
    max_upload_mb: int = 5

    # Database: PostgreSQL/PostGIS URL in production; local SQLite fallback for zero-config dev/demo.
    database_url: str = ""
    sqlite_path: str = str(BACKEND_DIR / "himshield.db")

    # Supabase (optional)
    supabase_url: str = ""
    supabase_service_role_key: str = ""
    supabase_jwt_secret: str = ""

    # Google Gemini (optional backend-only key)
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"

    # External data sources
    imd_api_key: str = ""
    imd_jwt_token: str = ""
    imd_api_base_url: str = "https://api.imd.gov.in/api/v1"
    open_meteo_base_url: str = "https://api.open-meteo.com/v1"
    maptiler_api_key: str = ""
    overpass_api_url: str = "https://overpass-api.de/api/interpreter"
    open_elevation_url: str = "https://api.open-elevation.com/api/v1/lookup"
    nasa_earthdata_token: str = ""

    # Optional SMTP email notifications
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from_email: str = ""

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_postgres(self) -> bool:
        return self.database_url.startswith(("postgres://", "postgresql://", "postgresql+"))

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    def safe_public_status(self) -> dict:
        """Non-secret runtime flags safe to expose in status endpoints."""
        return {
            "app_name": self.app_name,
            "version": self.app_version,
            "environment": self.app_env,
            "database_mode": "postgresql_postgis" if self.is_postgres else "sqlite_local_fallback",
            "supabase_configured": bool(self.supabase_url and self.supabase_jwt_secret),
            "gemini_configured": bool(self.gemini_api_key),
            "imd_configured": bool(self.imd_api_key or self.imd_jwt_token),
            "nasa_earthdata_configured": bool(self.nasa_earthdata_token),
            "smtp_configured": bool(self.smtp_host and self.smtp_from_email),
        }


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    settings = Settings()
    os.makedirs(settings.upload_dir, exist_ok=True)
    return settings
