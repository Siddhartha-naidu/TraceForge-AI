"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings for TraceForge AI backend."""

    model_config = SettingsConfigDict(
        env_file=str(Path(__file__).resolve().parent.parent / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    runner_mode: Literal["auto", "docker", "subprocess"] = "auto"
    sandbox_timeout_seconds: int = 25
    docker_image: str = "traceforge-runner:latest"
    allowed_origins: str = (
        "http://localhost:3000,http://127.0.0.1:3000,"
        "https://trace-force-ai.vercel.app,https://traceforge-ai.vercel.app"
    )
    max_retry_attempts: int = 2

    @property
    def cors_origins(self) -> list[str]:
        defaults = [
            "http://localhost:3000",
            "http://127.0.0.1:3000",
            "https://trace-force-ai.vercel.app",
            "https://traceforge-ai.vercel.app",
        ]
        configured = [o.strip() for o in self.allowed_origins.split(",") if o.strip()]
        return list(dict.fromkeys([*defaults, *configured]))


@lru_cache
def get_settings() -> Settings:
    return Settings()
