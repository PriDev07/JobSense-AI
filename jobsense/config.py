"""Settings, read from environment variables and an optional .env file."""

from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://jobsense:jobsense@localhost:5433/jobsense"

    embedding_provider: str = "local"
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    # Fixes the width of jobs.embedding. Changing it requires a new migration.
    embedding_dim: int = 384
    gemini_api_key: SecretStr | None = None
    gemini_model: str = "gemini-3.5-flash-lite"
    model_cache_dir: Path = Path("data/models")

    # Per client, for /match and /chat. 0 turns the limit off.
    llm_requests_per_minute: int = 10

    # Browser origins allowed to call the API, comma separated.
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    greenhouse_boards: str = (
        "stripe,databricks,anthropic,cloudflare,gitlab,datadog,mongodb,"
        "elastic,figma,reddit,coinbase,brex,vercel,scaleai"
    )

    @property
    def allowed_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
