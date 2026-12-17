"""Request and response shapes for the bio page pillar.

Every value that will be rendered into a public page is validated here,
because the public renderer is the one place where a creator supplied
string can reach another person's browser (BIO_PAGES.md, FR-12).
"""

from __future__ import annotations

import json
import re
from hashlib import sha256
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal, get_args

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    computed_field,
    field_validator,
    ValidationInfo,
)

from app import validation
from app.config import get_env
from app.themes import BioTheme

#: One page holds at most eight social icons (BIO_PAGES.md 2.1).
MAX_SOCIAL_ICONS = 8

SocialPlatform = Literal[
    "instagram",
    "youtube",
    "tiktok",
    "x",
    "facebook",
    "spotify",
    "telegram",
    "whatsapp",
    "email",
    "website",
    "threads",
    "snapchat",
    "whatsapp_channel",
]

SOCIAL_PLATFORMS: frozenset[str] = frozenset(get_args(SocialPlatform))

_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _own_hosts() -> frozenset[str]:
    """Hosts that belong to LinkPulse and must not appear in a page either."""
    return validation.own_hosts_from_base_url(get_env.PUBLIC_BASE_URL)


def _validate_public_url(value: str) -> str:
    """Validate a URL that a visitor's browser will be sent to."""
    return validation.validate_destination(
        value,
        own_hosts=_own_hosts(),
        max_length=get_env.MAX_URL_LENGTH,
    )


def _validate_media_url(value: str) -> str:
    base = (get_env.PUBLIC_BASE_URL or "").rstrip("/")
    if base and re.fullmatch(
        re.escape(base) + r"/api/v1/public/bio-media/[0-9a-f]{32}", value
    ):
        return value
    return _validate_public_url(value)


def _blank_to_none(value: str | None) -> str | None:
    """Store an empty text field as absent instead of as an empty string."""
    if value is None:
        return None

    stripped = value.strip()

    return stripped or None


class SocialIcon(BaseModel):
    """One platform entry in the profile's social row."""

    platform: SocialPlatform
    url: str = Field(max_length=2048)

    @field_validator("url")
    @classmethod
    def check_url(cls, value: str, info: ValidationInfo) -> str:
        platform = info.data.get("platform")

        if platform == "email":
            address = value[7:] if value.lower().startswith("mailto:") else value

            if not _EMAIL_PATTERN.match(address):
                raise ValueError(
                    "An email icon must be a mailto: address or an email address."
                )

            return f"mailto:{address}"

        if platform is None:
            # The platform itself was rejected; report that error alone.
            return value

        return _validate_public_url(value)


class ThemePresetOut(BaseModel):
    """One preset in the gallery, with the tokens needed to preview it."""

    id: str
    name: str
    mood: str
    free: bool
    background: dict[str, Any]
    text: str
    button: dict[str, Any]
    accent: str
    font: str
    css_variables: dict[str, str]


class BioHeader(BaseModel):
    model_config = ConfigDict(extra="forbid")

    layout: Literal["classic", "hero", "banner", "cutout", "shape"] = "classic"
    banner_url: str | None = Field(default=None, max_length=2048)
    name_font: Literal["theme", "geist", "manrope", "serif", "mono"] = "theme"
    name_color: str | None = Field(default=None, pattern=r"^#[0-9a-fA-F]{6}$")

    @field_validator("banner_url")
    @classmethod
    def check_banner(cls, value: str | None) -> str | None:
        return _validate_media_url(value) if value else None


class BioProfileUpdate(BaseModel):
    """A create-or-update of the creator's page.

    Fields that are left out keep their stored value, so a form can save
    only what the creator touched. ``username`` is required the first time.
    """

    username: str | None = Field(default=None, max_length=40)
    display_name: str | None = Field(default=None, max_length=60)
    bio: str | None = Field(default=None, max_length=160)
    avatar_url: str | None = None
    header: BioHeader | None = None
    social_icons: list[SocialIcon] | None = Field(
        default=None,
        max_length=MAX_SOCIAL_ICONS,
    )
    theme: BioTheme | None = None
    seo_title: str | None = Field(default=None, max_length=70)
    seo_description: str | None = Field(default=None, max_length=160)
    status: Literal["draft", "published"] | None = None

    @field_validator("username")
    @classmethod
    def check_username(cls, value: str | None) -> str | None:
        if value is None:
            return None

        return validation.normalize_username(value)

    @field_validator("avatar_url")
    @classmethod
    def check_avatar_url(cls, value: str | None) -> str | None:
        if not value:
            return None

        return _validate_media_url(value)

    @field_validator("display_name", "bio", "seo_title", "seo_description")
    @classmethod
    def strip_text(cls, value: str | None) -> str | None:
        return _blank_to_none(value)


class BioBlockOut(BaseModel):
    """A block as the owner's editor sees it."""

    id: int
    type: str
    sort_order: int
    title: str | None = None
    url: str | None = None
    short_link_id: int | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
    is_visible: bool = True

    model_config = ConfigDict(from_attributes=True)


class BioProfileOut(BaseModel):
    """The creator's page, including its blocks in display order."""

    id: int
    username: str
    display_name: str | None = None
    bio: str | None = None
    avatar_url: str | None = None
    header: BioHeader | None = None
    social_icons: list[SocialIcon] = Field(default_factory=list)
    theme: BioTheme = Field(default_factory=BioTheme)
    seo_title: str | None = None
    seo_description: str | None = None
    status: str = "draft"
    created_at: datetime
    updated_at: datetime
    blocks: list[BioBlockOut] = Field(default_factory=list)


    @computed_field
    @property
    def version(self) -> str:
        data = self.model_dump(mode="json", exclude={"version"})
        return sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


class UsernameAvailability(BaseModel):
    """The answer to the as-you-type availability check.

    The answer is never a reservation: the unique constraint decides the
    winner of a race (DATABASE_SCHEMA.md section 2).
    """

    available: bool
    reason: Literal["invalid", "reserved", "taken"] | None = None
    message: str | None = None


# --- Blocks ---------------------------------------------------------------

#: Every block a page may hold (BIO_PAGES.md 2.2).
BLOCK_TYPES: frozenset[str] = frozenset(
    {
        "link",
        "smart_link_ref",
        "header",
        "text",
        "image",
        "video_embed",
        "social_icons",
        "divider",
        "collection",
        "product",
        "form",
    }
)

VIDEO_PROVIDERS: frozenset[str] = frozenset({"youtube", "instagram", "tiktok"})
LINK_STYLES: frozenset[str] = frozenset({"normal", "featured"})

#: A page holds at most fifty blocks.
MAX_BLOCKS = 50

_MAX_TEXT_LENGTH = 300
_MAX_ALT_LENGTH = 300


class InvalidBlock(ValueError):
    """The submitted block is not valid for its type."""


@dataclass(frozen=True)
class ValidatedBlock:
    """A block reduced to the values that are actually stored.

    Fields the chosen type does not use are ``None``, so changing a block's
    type never leaves a stale destination behind.
    """

    type: str
    title: str | None
    url: str | None
    short_link_id: int | None
    payload: dict[str, Any]


def _public_url(value: str, field: str) -> str:
    try:
        return (_validate_media_url(value) if field in {"thumbnail", "image_url"}
                else _validate_public_url(value))
    except validation.InvalidDestination as error:
        raise InvalidBlock(f"{field}: {error}") from error


def _allowed_keys(block_type: str, payload: dict[str, Any], allowed: set[str]) -> None:
    unknown = set(payload) - allowed

    if unknown:
        names = ", ".join(sorted(unknown))
        raise InvalidBlock(f"A {block_type} block does not accept: {names}.")


def _required_text(
    payload: dict[str, Any],
    field: str,
    *,
    max_length: int = _MAX_TEXT_LENGTH,
) -> str:
    value = payload.get(field)

    if not isinstance(value, str) or not value.strip():
        raise InvalidBlock(f"A block of this type needs {field}.")

    text = value.strip()

    if len(text) > max_length:
        raise InvalidBlock(f"{field} must be {max_length} characters or fewer.")

    return text


def validate_block(
    *,
    type: str,
    title: str | None,
    url: str | None,
    short_link_id: int | None,
    payload: dict[str, Any] | None,
) -> ValidatedBlock:
    """Validate a block and return the exact values to store.

    The rules are a text inspection only: nothing is fetched, so a block
    destination obeys the same policy as a smart link (FR-12).
    """
    if type not in BLOCK_TYPES:
        raise InvalidBlock(f"Unknown block type: {type}.")

    body = dict(payload or {})

    if type == "link":
        _allowed_keys(type, body, {"style", "thumbnail"})

        label = (title or "").strip()

        if not label:
            raise InvalidBlock("A link block needs a title.")

        if not url:
            raise InvalidBlock("A link block needs a url.")

        style = body.get("style", "normal")

        if style not in LINK_STYLES:
            raise InvalidBlock("style must be normal or featured.")

        cleaned: dict[str, Any] = {"style": style}

        if body.get("thumbnail"):
            cleaned["thumbnail"] = _public_url(str(body["thumbnail"]), "thumbnail")

        return ValidatedBlock(
            type=type,
            title=label,
            url=_public_url(url, "url"),
            short_link_id=None,
            payload=cleaned,
        )

    if type in {"collection", "product", "form"}:
        fields = {"description"}
        if type == "collection":
            fields.add("links")
        _allowed_keys(type, body, fields)
        label = _required_text({"title": title}, "title", max_length=120)
        cleaned = {}
        if body.get("description") is not None:
            description = body["description"]
            if not isinstance(description, str) or len(description.strip()) > 240:
                raise InvalidBlock("Description must be 240 characters or fewer.")
            cleaned["description"] = description.strip()
        destination = None
        if type == "collection":
            links = body.get("links")
            if not isinstance(links, list) or not 1 <= len(links) <= 20:
                raise InvalidBlock("A collection needs 1 to 20 links.")
            cleaned["links"] = []
            for item in links:
                if not isinstance(item, dict) or not isinstance(item.get("url"), str):
                    raise InvalidBlock("Each collection link needs a title and URL.")
                _allowed_keys(type, item, {"title", "url"})
                cleaned["links"].append({
                    "title": _required_text(item, "title", max_length=120),
                    "url": _public_url(item["url"], "url"),
                })
        elif type == "product":
            if not url:
                raise InvalidBlock("A product needs a destination URL.")
            destination = _public_url(url, "url")
        return ValidatedBlock(type, label, destination, None, cleaned)

    if type == "smart_link_ref":
        _allowed_keys(type, body, set())

        if short_link_id is None:
            raise InvalidBlock("A smart link block needs short_link_id.")

        return ValidatedBlock(
            type=type,
            title=None,
            url=None,
            short_link_id=short_link_id,
            payload={},
        )

    if type == "header":
        _allowed_keys(type, body, {"text"})

        return ValidatedBlock(
            type=type,
            title=None,
            url=None,
            short_link_id=None,
            payload={"text": _required_text(body, "text", max_length=120)},
        )

    if type == "text":
        _allowed_keys(type, body, {"text"})

        return ValidatedBlock(
            type=type,
            title=None,
            url=None,
            short_link_id=None,
            payload={"text": _required_text(body, "text")},
        )

    if type == "image":
        _allowed_keys(type, body, {"image_url", "alt", "link_url"})

        image_url = body.get("image_url")

        if not isinstance(image_url, str):
            raise InvalidBlock("An image block needs image_url.")

        alt = _required_text(body, "alt", max_length=_MAX_ALT_LENGTH)
        image_payload = {
            "image_url": _public_url(image_url, "image_url"),
            "alt": alt,
        }

        if body.get("link_url"):
            image_payload["link_url"] = _public_url(
                str(body["link_url"]), "link_url"
            )

        return ValidatedBlock(
            type=type,
            title=None,
            url=None,
            short_link_id=None,
            payload=image_payload,
        )

    if type == "video_embed":
        _allowed_keys(type, body, {"provider", "video_url"})

        provider = body.get("provider")

        if provider not in VIDEO_PROVIDERS:
            raise InvalidBlock(
                "provider must be one of youtube, instagram or tiktok."
            )

        video_url = body.get("video_url")

        if not isinstance(video_url, str):
            raise InvalidBlock("A video block needs video_url.")

        return ValidatedBlock(
            type=type,
            title=None,
            url=None,
            short_link_id=None,
            payload={
                "provider": provider,
                "video_url": _public_url(video_url, "video_url"),
            },
        )

    # social_icons and divider carry no payload of their own.
    _allowed_keys(type, body, set())

    return ValidatedBlock(
        type=type,
        title=None,
        url=None,
        short_link_id=None,
        payload={},
    )


class BioBlockCreate(BaseModel):
    """A new block appended to the end of the page."""

    type: str = Field(max_length=24)
    title: str | None = Field(default=None, max_length=120)
    url: str | None = None
    short_link_id: int | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
    is_visible: bool = True


class BioDocumentBlock(BioBlockCreate):
    id: int | None = Field(default=None, gt=0, le=2147483647)


class BioDocumentSave(BaseModel):
    version: str | None = Field(pattern=r"^[a-f0-9]{64}$")
    profile: BioProfileUpdate
    blocks: list[BioDocumentBlock] | None = Field(default=None, max_length=MAX_BLOCKS)


class BioBlockUpdate(BaseModel):
    """A partial block edit. Omitted fields keep their stored value."""

    type: str | None = Field(default=None, max_length=24)
    title: str | None = Field(default=None, max_length=120)
    url: str | None = None
    short_link_id: int | None = None
    payload: dict[str, Any] | None = None
    is_visible: bool | None = None


class BioBlockReorder(BaseModel):
    """The full block order, as a list of block ids."""

    ordered_ids: list[int] = Field(min_length=1, max_length=MAX_BLOCKS)


# --- Public page ----------------------------------------------------------


class PublicBioBlock(BaseModel):
    """A block as the public renderer receives it.

    ``href`` is resolved at read time: a ``smart_link_ref`` block inherits
    the short URL of its link, so the renderer never has to know the link
    table. A block whose destination disappeared is already hidden in the
    database and never reaches this shape.
    """

    id: int
    type: str
    title: str | None = None
    href: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)


class PublicBioTheme(BaseModel):
    """The resolved theme of a page, as CSS variables plus raw tokens."""

    preset: str
    background: dict[str, Any]
    text: str
    accent: str
    button: dict[str, Any]
    font: str
    css_variables: dict[str, str]


class PublicBioOut(BaseModel):
    """A published page, addressed by username and never by id."""

    username: str
    display_name: str | None = None
    bio: str | None = None
    avatar_url: str | None = None
    header: BioHeader | None = None
    social_icons: list[SocialIcon] = Field(default_factory=list)
    seo_title: str | None = None
    seo_description: str | None = None
    theme: PublicBioTheme
    blocks: list[PublicBioBlock] = Field(default_factory=list)
    #: The free tier carries the "Made with LinkPulse" footer (BIO_PAGES.md 7).
    show_badge: bool = True


class PublicBlockClick(BaseModel):
    """The body of one block tap beacon."""

    block_id: int = Field(gt=0)

