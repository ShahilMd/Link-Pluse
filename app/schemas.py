from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator

from app import validation
from app.config import get_env


def _own_hosts() -> frozenset[str]:
    """Hosts that belong to LinkPulse itself and must not be linked to."""
    return validation.own_hosts_from_base_url(get_env.PUBLIC_BASE_URL)


class ShortLinkCreate(BaseModel):
    original_url: HttpUrl
    alias: str | None = Field(
        default=None,
        description="Optional custom short code (3-12 lowercase letters, digits, hyphens).",
    )

    @field_validator("original_url")
    @classmethod
    def check_destination(cls, value: HttpUrl) -> HttpUrl:
        validation.validate_destination(
            str(value),
            own_hosts=_own_hosts(),
            max_length=get_env.MAX_URL_LENGTH,
        )
        return value

    @field_validator("alias")
    @classmethod
    def check_alias(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return validation.normalize_alias(value)


class ShortLinkResponse(BaseModel):
    id: int
    original_url: str
    short_code: str
    short_url: str

    model_config = ConfigDict(from_attributes=True)


class LinkAnalyticResponse(BaseModel):
    short_code: str
    original_url: str
    total_clicks: int
    created_at: datetime
