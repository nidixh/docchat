"""Application settings loaded from environment variables / .env.

Uses pydantic-settings so configuration is validated at startup and every
knob is documented in one place. A missing or malformed value fails fast
instead of surfacing as a confusing runtime error later.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All runtime configuration for the backend."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    # LLM provider selection: "ollama" (local default) or "gemini" (cloud).
    llm_provider: str = "ollama"

    ollama_base_url: str = "http://localhost:11434"
    ollama_chat_model: str = "llama3.2"
    ollama_embed_model: str = "nomic-embed-text"

    gemini_api_key: str = ""
    gemini_chat_model: str = "gemini-2.0-flash"
    gemini_embed_model: str = "gemini-embedding-001"

    # Auth
    # HS256 wants >= 32 bytes of key material; the placeholder is long enough
    # to be valid but obviously not a real secret.
    jwt_secret: str = "change-me-to-a-random-32-byte-or-longer-secret"
    jwt_expires_minutes: int = 60

    # Storage
    database_url: str = "sqlite:///./app.db"
    upload_dir: str = "./uploads"
    max_upload_bytes: int = 5 * 1024 * 1024

    # CORS — the single browser origin allowed to call this API.
    frontend_origin: str = "http://localhost:5173"


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide settings singleton.

    Cached so every import sees the same instance; tests can call
    ``get_settings.cache_clear()`` after monkeypatching env vars.
    """
    return Settings()
