"""
Application configuration management.

Loads settings from .env file and provides type-safe access via Pydantic Settings.
"""

import os
from pathlib import Path
from functools import lru_cache
from pydantic_settings import BaseSettings
from pydantic import Field


# Project root directory
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    """Application settings loaded from environment variables / .env file."""

    # ---- Google Gemini ----
    google_api_key: str = Field(default="", description="Google Gemini API key")

    # ---- Application Mode ----
    dry_run: bool = Field(default=True, description="Simulate email sending")

    # ---- Database ----
    database_url: str = Field(
        default=f"sqlite:///{PROJECT_ROOT / 'data' / 'audit.db'}",
        description="SQLAlchemy database URL",
    )

    # ---- SMTP ----
    smtp_host: str = Field(default="smtp.gmail.com", description="SMTP server host")
    smtp_port: int = Field(default=587, description="SMTP server port")
    smtp_user: str = Field(default="", description="SMTP username")
    smtp_password: str = Field(default="", description="SMTP password")

    # ---- SendGrid ----
    sendgrid_api_key: str = Field(default="", description="SendGrid API key")

    # ---- Sender Identity ----
    sender_email: str = Field(
        default="finance@company.com", description="Sender email address"
    )
    sender_name: str = Field(default="Finance Team", description="Sender display name")

    # ---- Email Provider ----
    email_provider: str = Field(
        default="dry_run",
        description="Email provider: 'smtp', 'sendgrid', or 'dry_run'",
    )

    # ---- FastAPI ----
    api_host: str = Field(default="0.0.0.0", description="API server host")
    api_port: int = Field(default=8000, description="API server port")

    # ---- LangSmith ----
    langchain_tracing_v2: bool = Field(default=False, description="Enable LangSmith tracing")
    langchain_api_key: str = Field(default="", description="LangSmith API key")
    langchain_project: str = Field(
        default="finance-followup-agent", description="LangSmith project name"
    )

    # ---- Logging ----
    log_level: str = Field(default="INFO", description="Logging level")

    model_config = {
        "env_file": str(PROJECT_ROOT / ".env"),
        "env_file_encoding": "utf-8",
        "case_sensitive": False,
        "extra": "ignore",
    }


@lru_cache()
def get_settings() -> Settings:
    """Get cached application settings singleton."""
    return Settings()


def get_data_dir() -> Path:
    """Get the data directory path, creating it if needed."""
    data_dir = PROJECT_ROOT / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir


def get_logs_dir() -> Path:
    """Get the logs directory path, creating it if needed."""
    logs_dir = PROJECT_ROOT / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    return logs_dir
