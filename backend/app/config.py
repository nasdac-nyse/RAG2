from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Feature Intelligence Agent"
    debug: bool = False
    database_url: str = "sqlite+aiosqlite:///./data/feature_intelligence.db"
    upload_dir: str = "./uploads"
    chroma_persist_dir: str = "./data/chroma"

    llm_provider: Literal[
        "openai", "groq", "mistral", "openrouter", "gemini", "anthropic"
    ] = "openai"
    llm_model: str = "gpt-4o-mini"
    llm_temperature: float = 0.0
    llm_max_tokens: int = 8192

    openai_api_key: str = ""
    groq_api_key: str = ""
    mistral_api_key: str = ""
    openrouter_api_key: str = ""
    gemini_api_key: str = ""
    anthropic_api_key: str = ""

    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_provider: Literal["local", "openai"] = "local"

    chunk_size: int = 1000
    chunk_overlap: int = 200
    top_k_retrieval: int = 10

    tesseract_cmd: str = ""
    cors_origins: str = "http://localhost:5173,http://localhost:3000"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
