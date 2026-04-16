from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="JOB_BOT_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # App
    api_title: str = "Job Application Bot API"
    debug: bool = False
    public_base_url: str = Field(
        default="http://127.0.0.1:8000",
        description="Fallback base URL for artifact download_url when no HTTP Request is available.",
    )
    cors_allowed_origins: str = Field(
        default=(
            "http://127.0.0.1:5173,http://localhost:5173,"
            "http://127.0.0.1:3000,http://localhost:3000,"
            "http://127.0.0.1:8000,http://localhost:8000"
        ),
        description="Comma-separated browser origins allowed for CORS (local Vite/proxy + direct API).",
    )

    # Postgres
    database_url: str = Field(
        default="postgresql+psycopg://postgres:postgres@localhost:5432/jobbot",
        description="SQLAlchemy URL (sync psycopg driver).",
    )

    # Qdrant
    qdrant_url: str = "http://localhost:6333"
    qdrant_api_key: str | None = None
    qdrant_collection_jobs: str = "job_embeddings"
    qdrant_collection_preferences: str = "preference_embeddings"

    # OpenAI
    openai_api_key: str | None = None
    openai_embedding_model: str = "text-embedding-3-small"
    openai_embedding_dimensions: int = 1536

    # Config paths (repo root relative)
    config_dir: Path = Field(default_factory=lambda: Path("config"))

    # Optional web search (SerpAPI) for intent-driven careers URL discovery — not per-employer board config.
    serpapi_api_key: str | None = None

    # Discovery connectors (optional legacy; empty disables source for legacy POST without intent)
    discovery_greenhouse_board_token: str | None = None
    discovery_ashby_org_slug: str | None = None
    discovery_lever_company_page_url: str | None = None
    discovery_generic_careers_url: str | None = None

    # Feature flags
    discovery_enable_lever: bool = False
    discovery_enable_generic_scraper: bool = True

    # Throttling
    discovery_cooldown_seconds: int = 30
    domain_pacing_enabled: bool = Field(
        default=True,
        description="Enforce per-domain min_delay from domain_policies + domain_pacing_state (M5).",
    )
    default_domain_min_delay_ms: int = Field(
        default=0,
        ge=0,
        description="When no domain_policies row exists, use this min delay between outbound fetches to the same host.",
    )

    # Logging (M5; LOCAL_CONFIG_FORMATS.md — no secrets in log output)
    log_format: str = Field(default="text", description='Log line format: "text" or "json".')
    log_level: str = Field(default="INFO", description="Backend package log level.")

    # Artifacts
    artifact_dir: Path = Field(default_factory=lambda: Path("data/artifacts"))

    # Mongo deferred — events in Postgres for M2
    use_mongo_events: bool = False

    @model_validator(mode="after")
    def fill_openai_api_key_from_env(self) -> "Settings":
        if self.openai_api_key is None:
            k = os.environ.get("OPENAI_API_KEY")
            if k:
                self.openai_api_key = k
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
