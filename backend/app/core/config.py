"""Application configuration via Pydantic Settings (reads `.env`)."""
from __future__ import annotations

from functools import lru_cache

from pydantic import model_validator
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

    # Fallback username/password auth (disabled by default).
    # When enabled, admin_username / admin_password_hash / jwt_secret are required.
    fallback_auth_enabled: bool = False
    admin_username: str = ""
    admin_password_hash: str = ""  # bcrypt hash — never plaintext
    jwt_secret: str = ""
    jwt_ttl_hours: int = 8
    cookie_secure: bool = True  # set False only for HTTP local/intranet testing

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

    @model_validator(mode="after")
    def _require_fallback_credentials(self) -> "Settings":
        """Refuse to start with fallback auth enabled but credentials missing."""
        if self.fallback_auth_enabled:
            missing = [
                name
                for name, value in (
                    ("ADMIN_USERNAME", self.admin_username),
                    ("ADMIN_PASSWORD_HASH", self.admin_password_hash),
                    ("JWT_SECRET", self.jwt_secret),
                )
                if not value
            ]
            if missing:
                raise ValueError(
                    "FALLBACK_AUTH_ENABLED=true requires "
                    + ", ".join(missing)
                )
        return self


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
