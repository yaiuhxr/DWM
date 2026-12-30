"""Application configuration via environment variables."""
from __future__ import annotations

import secrets
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "RetailIQ"
    app_version: str = "1.0.0"
    api_prefix: str = "/api/v1"
    environment: str = "development"
    debug: bool = False

    allowed_origins: str = (
        "http://localhost:5173,http://127.0.0.1:5173,"
        "http://localhost:8080,http://127.0.0.1:8080,"
        "http://localhost:4173,http://127.0.0.1:4173"
    )

    secret_key: str = ""
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    refresh_token_expire_days: int = 7

    rate_limit_per_minute: int = 240
    auth_rate_limit_per_minute: int = 30

    database_url: str = "sqlite:///./data/retailiq.db"
    db_pool_size: int = 10
    db_max_overflow: int = 20
    db_pool_recycle_seconds: int = 1800

    data_dir: str = "./data"
    frontend_dist_dir: str = "./static"
    max_upload_mb: int = 50
    max_logo_mb: int = 5
    report_retention_days: int = 30
    report_timeout_seconds: int = 180
    max_background_workers: int = 3
    cache_ttl_seconds: int = 300

    seed_demo_data: bool = True
    demo_user_email: str = ""
    demo_user_password: str = ""
    demo_user_name: str = "RetailIQ Analyst"

    @field_validator("database_url", mode="before")
    @classmethod
    def _clean_db_url(cls, v: str) -> str:
        url = (v or "sqlite:///./data/retailiq.db").strip()
        # Normalize cloud-provider PostgreSQL schemes for SQLAlchemy 2.0 + psycopg2
        if url.startswith("postgres://"):
            url = "postgresql+psycopg2://" + url[len("postgres://") :]
        elif url.startswith("postgresql://"):
            url = "postgresql+psycopg2://" + url[len("postgresql://") :]
        return url

    @property
    def cors_origins(self) -> List[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    @property
    def data_path(self) -> Path:
        p = Path(self.data_dir)
        p.mkdir(parents=True, exist_ok=True)
        for sub in ("uploads", "models", "reports", "logos", "samples"):
            (p / sub).mkdir(parents=True, exist_ok=True)
        return p

    @property
    def uploads_dir(self) -> Path:
        return self.data_path / "uploads"

    @property
    def models_dir(self) -> Path:
        return self.data_path / "models"

    @property
    def reports_dir(self) -> Path:
        return self.data_path / "reports"

    @property
    def logos_dir(self) -> Path:
        return self.data_path / "logos"

    @property
    def samples_dir(self) -> Path:
        return self.data_path / "samples"

    def resolve_secret_key(self) -> str:
        placeholder_markers = ("replace-with", "change-me", "changeme", "your-secret")
        key = (self.secret_key or "").strip()
        is_placeholder = any(m in key.lower() for m in placeholder_markers)
        if key and not is_placeholder and len(key) >= 24:
            return key
        if self.environment.lower() == "production":
            raise RuntimeError(
                "SECRET_KEY environment variable must be set to a secure random value "
                "(>= 24 chars) in production."
            )
        # In development/testing, generate and persist a random local secret (never hardcoded).
        secret_file = self.data_path / ".jwt_secret"
        if secret_file.exists():
            stored = secret_file.read_text(encoding="utf-8").strip()
            if len(stored) >= 32:
                return stored
        generated = secrets.token_urlsafe(48)
        secret_file.write_text(generated, encoding="utf-8")
        return generated


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    _ = settings.data_path  # Ensure directories exist
    return settings
