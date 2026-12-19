import os
from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_DIR.parent
CONTAINER_DATA_DIR = Path("/app/data")
VERCEL_DATA_DIR = Path("/tmp/opencrewbot")
IS_VERCEL = bool(os.getenv("VERCEL"))

if IS_VERCEL:
    VERCEL_DATA_DIR.mkdir(parents=True, exist_ok=True)


class Settings(BaseSettings):
    """Application settings loaded from environment variables and optional .env file."""

    app_name: str = "OpenCrewBot 2.0 — Intelligent Chief of Staff"
    app_env: str = "development"
    log_level: str = "INFO"

    database_url: str = f"sqlite:///{((VERCEL_DATA_DIR if IS_VERCEL else BACKEND_DIR) / 'opencrewbot_m1.db').as_posix()}"
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    # Configurable LLM provider: auto | openai | anthropic | gemini | gemini_enterprise | groq | openrouter | ollama | openai_compatible | fallback
    llm_provider: str = "auto"
    llm_model: str = "gpt-4o-mini"
    llm_api_key: str = ""
    llm_base_url: str = ""
    llm_timeout_seconds: int = 30
    llm_fallback_provider: str = ""
    llm_fallback_model: str = ""
    openai_api_key: str = ""
    gemini_api_key: str = ""
    google_cloud_project: str = ""
    google_cloud_location: str = "global"
    anthropic_api_key: str = ""
    groq_api_key: str = ""
    openrouter_api_key: str = ""

    # Optional token for API write protection
    api_access_token: str = ""

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def data_dir(self) -> Path:
        configured = os.getenv("APP_DATA_DIR", "").strip()
        if configured:
            return Path(configured).expanduser().resolve()
        if IS_VERCEL:
            return VERCEL_DATA_DIR
        if Path("/app/app").is_dir():
            return CONTAINER_DATA_DIR
        return PROJECT_ROOT / "data"


@lru_cache
def get_settings() -> Settings:
    return Settings()
