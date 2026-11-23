from pydantic_settings import BaseSettings, SettingsConfigDict


class EnvLoader(BaseSettings):
    """Load environment variables from .env file."""

    DATABASE_URL: str

    # Trusted public origin used to build short URLs.
    # Required in production: it prevents a forged Host header from making the
    # API hand out links that point at an attacker's domain (PRD FR-03).
    # When unset, the request base URL is used as a development fallback.
    PUBLIC_BASE_URL: str | None = None

    # Maximum accepted length of a submitted destination URL.
    MAX_URL_LENGTH: int = 2048

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
    )


get_env = EnvLoader()
