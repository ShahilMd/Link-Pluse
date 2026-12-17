from pydantic import AliasChoices, Field, SecretStr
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

    # Authentication settings. Identity is owned by the auth server, which
    # publishes its signing keys on a JWKS endpoint. When these are not set,
    # protected endpoints fail closed instead of allowing anonymous access.
    AUTH_JWKS_URL: str | None = None
    AUTH_ISSUER: str | None = None
    AUTH_AUDIENCE: str | None = None

    # Public bio page beacons. The public renderer lives on another origin
    # (the web app), so these are the only cross-origin calls the API
    # accepts. Empty means no cross-origin request is allowed.
    BIO_EVENT_ORIGINS: str | None = None


    CLOUDINARY_CLOUD_NAME: str | None = Field(
        default=None, validation_alias=AliasChoices("CLOUDINARY_CLOUD_NAME", "CLOUD_NAME"),
    )
    CLOUDINARY_API_KEY: SecretStr | None = Field(
        default=None, validation_alias=AliasChoices("CLOUDINARY_API_KEY", "CLOUD_API_KEY"),
    )
    CLOUDINARY_API_SECRET: SecretStr | None = Field(
        default=None, validation_alias=AliasChoices("CLOUDINARY_API_SECRET", "CLOUD_API_SECRET"),
    )
    CLOUDINARY_URL: SecretStr | None = Field(
        default=None, validation_alias=AliasChoices("CLOUDINARY_URL", "CLOUD_API_ENVIROMENT_VARIABLE"),
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    def bio_event_origins(self) -> list[str]:
        """Return the allowed beacon origins as a clean list."""
        if not self.BIO_EVENT_ORIGINS:
            return []

        return [
            origin.strip().rstrip("/")
            for origin in self.BIO_EVENT_ORIGINS.split(",")
            if origin.strip()
        ]


get_env = EnvLoader()
