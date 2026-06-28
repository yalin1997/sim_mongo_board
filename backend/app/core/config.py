"""Application configuration via Pydantic Settings (reads `.env`)."""
from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Strongly-typed application settings, loaded from environment / `.env`."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # MongoDB connection
    mongodb_uri: str = "mongodb://localhost:27017"
    db_name: str = "jobs"
    collection_name: str = "jobs"
    audit_collection_name: str = "job_audit"

    # Safety / behaviour
    read_only: bool = True
    schema_sample_size: int = 200
    schema_max_depth: int = 2
    max_page_size: int = 100
    enable_text_index: bool = False
    actor_header: str = "X-Actor"

    # CORS — explicit allowlist, never "*"
    cors_allow_origins: str = "http://localhost:5173"

    # Mongo client tuning
    mongo_server_selection_timeout_ms: int = 3000
    mongo_max_pool_size: int = 20
    mongo_connect_timeout_ms: int = 3000

    # Logging
    log_level: str = "INFO"

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse the comma-separated CORS allowlist into a list."""
        return [o.strip() for o in self.cors_allow_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
