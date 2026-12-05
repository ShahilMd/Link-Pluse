from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator

from app import validation
from app.config import get_env


def _own_hosts() -> frozenset[str]:
    """Hosts that belong to LinkPulse itself and must not be linked to."""
    return validation.own_hosts_from_base_url(get_env.PUBLIC_BASE_URL)


class ShortLinkCreate(BaseModel):
    original_url: HttpUrl
    title: str | None = Field(
        default=None,
        max_length=120,
        description="Optional display title for the dashboard.",
    )
    alias: str | None = Field(
        default=None,
        description="Optional custom short code (3-12 lowercase letters, digits, hyphens).",
    )
    campaign_id: int | None = Field(
        default=None,
        ge=1,
        description="Optional campaign of the caller to group this link under.",
    )
    deep_link_enabled: bool = Field(
        default=True,
        description="Open the destination in its own app when the visitor has it.",
    )
    og_title: str | None = Field(default=None, max_length=200)
    og_description: str | None = Field(default=None, max_length=300)
    og_image: str | None = Field(default=None, max_length=2048)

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

    @field_validator("og_image")
    @classmethod
    def check_og_image(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return validation.validate_destination(
            value,
            own_hosts=_own_hosts(),
            max_length=get_env.MAX_URL_LENGTH,
        )


class ShortLinkPatch(BaseModel):
    """A partial update of one link.

    Fields that are **omitted keep their stored value**; a nullable field
    sent as ``null`` clears it. This is the same semantics as
    ``PUT /bio/profile`` (D-24), so a stale second tab never blanks a
    field it never loaded. Every URL is checked against the smart-link
    destination policy (FR-12).
    """

    original_url: HttpUrl | None = None
    title: str | None = Field(default=None, max_length=120)
    campaign_id: int | None = Field(default=None, ge=1)
    deep_link_enabled: bool | None = None
    og_title: str | None = Field(default=None, max_length=200)
    og_description: str | None = Field(default=None, max_length=300)
    og_image: str | None = Field(default=None, max_length=2048)

    @field_validator("original_url")
    @classmethod
    def check_destination(cls, value: HttpUrl | None) -> HttpUrl | None:
        if value is None:
            return None
        validation.validate_destination(
            str(value),
            own_hosts=_own_hosts(),
            max_length=get_env.MAX_URL_LENGTH,
        )
        return value

    @field_validator("og_image")
    @classmethod
    def check_og_image(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return validation.validate_destination(
            value,
            own_hosts=_own_hosts(),
            max_length=get_env.MAX_URL_LENGTH,
        )


class ShortLinkResponse(BaseModel):
    id: int
    original_url: str
    short_code: str
    short_url: str
    deep_link_enabled: bool = True
    og_title: str | None = None
    og_description: str | None = None
    og_image: str | None = None

    model_config = ConfigDict(from_attributes=True)


class LinkAnalyticResponse(BaseModel):
    short_code: str
    original_url: str
    total_clicks: int
    created_at: datetime


class AnalyticsRangeOut(BaseModel):
    from_date: date = Field(alias="from")
    to_date: date = Field(alias="to")
    timezone: str


class DailyAnalyticsOut(BaseModel):
    date: date
    clicks: int
    app_routing_attempts: int


class BreakdownOut(BaseModel):
    clicks: int
    is_other: bool = False


class ReferrerOut(BreakdownOut):
    host: str | None


class SourceAppOut(BreakdownOut):
    app: str | None


class CountryOut(BreakdownOut):
    country: str | None


class DeviceOut(BreakdownOut):
    label: str | None


class DeviceBreakdownOut(BaseModel):
    device_type: list[DeviceOut]
    os: list[DeviceOut]
    browser: list[DeviceOut]


class DeepLinkAnalyticsOut(BaseModel):
    eligible: int
    android_intent: int
    ios_interstitial: int
    interstitial_tap: int
    web_fallback: int
    direct_web_redirects: int
    success_estimate: float | None


class SmartLinkAnalyticsOut(BaseModel):
    total_clicks: int
    range: AnalyticsRangeOut
    include_bots: bool
    known_bot_clicks: int
    bot_clicks_excluded: int
    daily: list[DailyAnalyticsOut]
    referrers: list[ReferrerOut]
    source_apps: list[SourceAppOut]
    devices: DeviceBreakdownOut
    countries: list[CountryOut]
    deep_link: DeepLinkAnalyticsOut
    definitions: dict[str, str]


class AnalyticsOut(SmartLinkAnalyticsOut, LinkAnalyticResponse):
    """Per-link report; preserves the existing link metadata."""


class RankedLinkOut(BaseModel):
    id: int
    short_code: str
    title: str | None
    clicks: int


class AllLinksAnalyticsOut(SmartLinkAnalyticsOut):
    top_links: list[RankedLinkOut]


class CampaignLinkAnalyticsOut(RankedLinkOut):
    campaign_id: int


class CampaignAnalyticsOut(AllLinksAnalyticsOut):
    campaign_id: int | None
    campaign_name: str | None
    total_links: int
    links: list[CampaignLinkAnalyticsOut]
    next_after_id: int | None


class OverviewAnalyticsOut(BaseModel):
    range: AnalyticsRangeOut
    total_links: int
    active_links: int
    disabled_links: int
    total_clicks: int
    bio_page_views: int
    today_clicks: int
    yesterday_clicks: int
    daily: list[DailyAnalyticsOut]
    top_links: list[RankedLinkOut]
    deep_link: DeepLinkAnalyticsOut
    include_bots: bool
    known_bot_clicks: int
    bot_clicks_excluded: int
    definitions: dict[str, str]


class BioDailyAnalyticsOut(BaseModel):
    date: date
    page_views: int
    block_clicks: int


class BioViewBreakdownOut(BaseModel):
    views: int
    is_other: bool = False


class BioReferrerOut(BioViewBreakdownOut):
    host: str | None


class BioSourceAppOut(BioViewBreakdownOut):
    app: str | None


class BioCountryOut(BioViewBreakdownOut):
    country: str | None


class BioDeviceOut(BioViewBreakdownOut):
    label: str | None


class BioDeviceBreakdownOut(BaseModel):
    device_type: list[BioDeviceOut]
    os: list[BioDeviceOut]


class BioBlockAnalyticsOut(BaseModel):
    id: int
    type: str
    title: str | None
    is_visible: bool
    clicks: int
    ctr: float | None
    share_percent: float


class BioAnalyticsOut(BaseModel):
    profile_id: int | None
    username: str | None
    range: AnalyticsRangeOut
    include_bots: bool
    page_views: int
    block_clicks: int
    engagement_rate: float | None
    known_bot_views: int
    known_bot_block_clicks: int
    bot_views_excluded: int
    bot_block_clicks_excluded: int
    daily: list[BioDailyAnalyticsOut]
    referrers: list[BioReferrerOut]
    source_apps: list[BioSourceAppOut]
    devices: BioDeviceBreakdownOut
    countries: list[BioCountryOut]
    blocks: list[BioBlockAnalyticsOut]
    top_blocks: list[BioBlockAnalyticsOut]
    unattributed_block_clicks: int
    definitions: dict[str, str]


class DeepLinkBeacon(BaseModel):
    """A funnel signal sent by the interstitial page."""

    code: str = Field(max_length=12)
    action: str = Field(max_length=32)


class LinkOut(BaseModel):
    """A link as the dashboard sees it (API_SPEC.md section 3)."""

    id: int
    short_code: str
    short_url: str
    original_url: str
    title: str | None = None
    campaign_id: int | None = None
    status: str = "active"
    deep_link_enabled: bool = True
    og_title: str | None = None
    og_description: str | None = None
    og_image: str | None = None
    created_at: datetime
    updated_at: datetime
    #: Recorded clicks in the last 30 days: known humans only, and the
    #: interstitial funnel signals are not clicks (ANALYTICS_SPEC 2.1).
    total_clicks_30d: int = 0

    model_config = ConfigDict(from_attributes=True)


class LinkPage(BaseModel):
    """A page of links."""

    items: list[LinkOut]
    next_cursor: str | None = None


class MeResponse(BaseModel):
    """The signed in creator."""

    id: str
    email: str
    display_name: str | None = None
    plan: str = "free"
    email_verified: bool = False
