"""Centralized application configuration.

All configuration is sourced from environment variables (see .env.example).
No secrets are hardcoded. Values are validated at startup via Pydantic so the
app fails fast with a clear error instead of failing later mid-request.
"""
from __future__ import annotations

from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # --- Core ---
    app_env: str = Field(default="development")
    log_level: str = Field(default="INFO")
    api_key: str = Field(default="", description="Static key required on protected endpoints")

    # --- Database ---
    database_url: str = Field(default="sqlite:///./research.db")

    # --- LLM ---
    anthropic_api_key: str = Field(default="")
    anthropic_model: str = Field(default="claude-sonnet-5")

    # --- Search provider ---
    search_provider: str = Field(default="tavily")  # tavily | serpapi | mock
    tavily_api_key: str = Field(default="")
    serpapi_api_key: str = Field(default="")

    # --- Agent loop guardrails ---
    max_queries_per_job: int = Field(default=6, ge=1, le=20)
    max_sources_per_query: int = Field(default=4, ge=1, le=10)
    max_refine_iterations: int = Field(default=2, ge=0, le=5)
    fetch_timeout_seconds: int = Field(default=15, ge=1, le=60)
    max_source_chars: int = Field(default=12000, ge=1000)
    extraction_min_confidence: float = Field(default=0.55, ge=0.0, le=1.0)

    # --- Delivery: Email ---
    smtp_host: str = Field(default="")
    smtp_port: int = Field(default=587)
    smtp_username: str = Field(default="")
    smtp_password: str = Field(default="")
    smtp_use_tls: bool = Field(default=True)
    report_from_email: str = Field(default="reports@example.com")

    # --- Delivery: Notion ---
    notion_api_key: str = Field(default="")
    notion_database_id: str = Field(default="")

    # --- Webhooks (outbound delivery confirmations, optional) ---
    webhook_signing_secret: str = Field(default="")

    @field_validator("search_provider")
    @classmethod
    def _validate_provider(cls, v: str) -> str:
        allowed = {"tavily", "serpapi", "mock"}
        if v not in allowed:
            raise ValueError(f"search_provider must be one of {allowed}")
        return v


@lru_cache
def get_settings() -> Settings:
    return Settings()
