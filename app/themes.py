"""Bio page theme presets, resolution and contrast rules.

The public page is styled entirely by CSS custom properties, so a theme is
just a token set: one stylesheet, data-driven presets, no per-theme CSS
(BIO_PAGES.md 3.3). This module is the single source of truth for those
tokens — the API validates against it and the public renderer reads it.

Hex values were tuned against DESIGN_PLAN.md section 5 so that every preset
satisfies WCAG AA for body text and button text; the unit tests recompute
the ratios, so a future edit cannot quietly break the gate.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_serializer,
    model_validator,
    ValidationInfo,
)

BackgroundType = Literal["solid", "gradient"]
ButtonStyle = Literal["filled", "outline", "soft-shadow", "hard-shadow", "glass"]
ButtonRadius = Literal["none", "sm", "md", "full"]
FontName = Literal[
    "inter",
    "space-grotesk",
    "dm-sans",
    "plus-jakarta-sans",
    "sora",
    "fraunces",
]
BackgroundPattern = Literal["none", "grid", "contour", "halo", "stripes", "dots"]

DEFAULT_THEME_PRESET = "midnight"
DEFAULT_THEME: dict[str, Any] = {"preset": DEFAULT_THEME_PRESET, "overrides": {}}

#: AA needs 4.5:1 for normal size text.
MIN_CONTRAST_RATIO = 4.5

#: A theme override document is a handful of tokens, never a payload.
MAX_THEME_OVERRIDES_BYTES = 4096

#: Plans that may use every preset and override the tokens.
PAID_PLANS = frozenset({"creator", "pro"})

_HEX_PATTERN = re.compile(r"^#[0-9a-fA-F]{6}$")

#: Carried into the JSON Schema so the zod mirror can reuse the same rule.
_HEX_SCHEMA_EXTRA = {"pattern": _HEX_PATTERN.pattern}


class ThemeError(ValueError):
    """The theme cannot be used as submitted."""


class ThemeNotAllowed(ThemeError):
    """The theme needs a plan the creator does not have yet."""


class ThemeContrastError(ThemeError):
    """The theme would render text below the AA contrast floor."""


# --- Preset data ----------------------------------------------------------


@dataclass(frozen=True)
class ThemePreset:
    """One complete look, as data."""

    id: str
    name: str
    mood: str
    background_type: BackgroundType
    background_from: str
    background_to: str | None
    text: str
    button_bg: str
    button_text: str
    accent: str
    button_style: ButtonStyle
    button_radius: ButtonRadius
    font: FontName
    pattern: BackgroundPattern
    free: bool


PRESETS: dict[str, ThemePreset] = {
    preset.id: preset
    for preset in (
        ThemePreset(
            id="midnight",
            name="Midnight",
            mood="Premium dark, the default",
            background_type="gradient",
            background_from="#0F172A",
            background_to="#312E81",
            text="#F2F4F8",
            button_bg="#FFFFFF",
            button_text="#14171F",
            accent="#8B73FF",
            button_style="filled",
            button_radius="full",
            font="inter",
            pattern="none",
            free=True,
        ),
        ThemePreset(
            id="paper",
            name="Paper",
            mood="Minimal editorial",
            background_type="solid",
            background_from="#F7F5F0",
            background_to=None,
            text="#14171F",
            button_bg="#F7F5F0",
            button_text="#14171F",
            accent="#6C4DF6",
            button_style="outline",
            button_radius="md",
            font="inter",
            pattern="none",
            free=True,
        ),
        ThemePreset(
            id="sunset-pop",
            name="Sunset Pop",
            mood="Bold lifestyle creators",
            background_type="gradient",
            background_from="#FF7A59",
            background_to="#FF3D8A",
            text="#1A0B12",
            button_bg="#FFFFFF",
            button_text="#1A0B12",
            accent="#7A1238",
            button_style="glass",
            button_radius="full",
            font="space-grotesk",
            pattern="none",
            free=False,
        ),
        ThemePreset(
            id="mint-fresh",
            name="Mint Fresh",
            mood="Clean wellness and deals",
            background_type="solid",
            background_from="#E8FBF4",
            background_to=None,
            text="#0B3B2E",
            button_bg="#0B7A55",
            button_text="#FFFFFF",
            accent="#0E9F6E",
            button_style="filled",
            button_radius="full",
            font="dm-sans",
            pattern="none",
            free=True,
        ),
        ThemePreset(
            id="mono",
            name="Mono",
            mood="Street and tech",
            background_type="solid",
            background_from="#111111",
            background_to=None,
            text="#FFFFFF",
            button_bg="#FFFFFF",
            button_text="#111111",
            accent="#E5E5E5",
            button_style="hard-shadow",
            button_radius="sm",
            font="space-grotesk",
            pattern="none",
            free=True,
        ),
        ThemePreset(
            id="ocean",
            name="Ocean",
            mood="Calm professional",
            background_type="gradient",
            background_from="#0A2540",
            background_to="#155E86",
            text="#EAF6FF",
            button_bg="#7FE3FF",
            button_text="#052330",
            accent="#7FE3FF",
            button_style="soft-shadow",
            button_radius="md",
            font="sora",
            pattern="none",
            free=False,
        ),
        ThemePreset(
            id="candy",
            name="Candy",
            mood="Beauty and fashion",
            background_type="solid",
            background_from="#FFF0F6",
            background_to=None,
            text="#3A1224",
            button_bg="#C81E77",
            button_text="#FFFFFF",
            accent="#EC4FA0",
            button_style="filled",
            button_radius="full",
            font="plus-jakarta-sans",
            pattern="none",
            free=False,
        ),
        ThemePreset(
            id="forest",
            name="Forest",
            mood="Earthy, sustainable brands",
            background_type="solid",
            background_from="#10231A",
            background_to=None,
            text="#EAF7EF",
            button_bg="#10231A",
            button_text="#9FE6B8",
            accent="#9FE6B8",
            button_style="outline",
            button_radius="sm",
            font="fraunces",
            pattern="none",
            free=False,
        ),
        ThemePreset(
            id="electric",
            name="Electric",
            mood="Gaming and tech",
            background_type="solid",
            background_from="#0B0D12",
            background_to=None,
            text="#F5F7FA",
            button_bg="#C8F542",
            button_text="#0B0D12",
            accent="#C8F542",
            button_style="filled",
            button_radius="sm",
            font="sora",
            pattern="grid",
            free=False,
        ),
        ThemePreset(
            id="royal",
            name="Royal",
            mood="Luxe premium",
            background_type="gradient",
            background_from="#1E1145",
            background_to="#3B1D78",
            text="#F6F1FF",
            button_bg="#F5C542",
            button_text="#2A1B00",
            accent="#F5C542",
            button_style="filled",
            button_radius="md",
            font="fraunces",
            pattern="none",
            free=False,
        ),
        ThemePreset(
            id="clay-studio",
            name="Clay Studio",
            mood="Terracotta and parchment with editorial type",
            background_type="gradient",
            background_from="#FFF1DB",
            background_to="#EDBB9F",
            text="#3C201A",
            button_bg="#773628",
            button_text="#FFF8EF",
            accent="#A34B35",
            button_style="soft-shadow",
            button_radius="md",
            font="fraunces",
            pattern="none",
            free=True,
        ),
        ThemePreset(
            id="voltage",
            name="Voltage",
            mood="Citron buttons on a dark violet grid",
            background_type="solid",
            background_from="#191130",
            background_to=None,
            text="#F8F2FF",
            button_bg="#DEFA65",
            button_text="#231537",
            accent="#BBA1FF",
            button_style="hard-shadow",
            button_radius="none",
            font="space-grotesk",
            pattern="grid",
            free=True,
        ),
        ThemePreset(
            id="blue-hour",
            name="Blue Hour",
            mood="Cobalt dusk with frosted sky-blue buttons",
            background_type="gradient",
            background_from="#141B44",
            background_to="#315B9E",
            text="#FAFBFF",
            button_bg="#DCEBFF",
            button_text="#1C3157",
            accent="#AFC8FA",
            button_style="glass",
            button_radius="full",
            font="sora",
            pattern="none",
            free=True,
        ),
        ThemePreset(
            id="lavender-haze",
            name="Lavender Haze",
            mood="Soft lilac and blush with fine plum outlines",
            background_type="gradient",
            background_from="#F1EAFF",
            background_to="#FCE8F0",
            text="#3B244D",
            button_bg="#F8F0FF",
            button_text="#5A3670",
            accent="#8D68B5",
            button_style="outline",
            button_radius="full",
            font="plus-jakarta-sans",
            pattern="none",
            free=True,
        ),
        ThemePreset(
            id="prism-tide",
            name="Prism Tide",
            mood="Tidal contours and aqua glass",
            background_type="gradient",
            background_from="#0C2331",
            background_to="#255D61",
            text="#F4FFFF",
            button_bg="#B6FFE2",
            button_text="#092C2B",
            accent="#54E7C9",
            button_style="glass",
            button_radius="full",
            font="space-grotesk",
            pattern="contour",
            free=True,
        ),
        ThemePreset(
            id="afterlight",
            name="Afterlight",
            mood="Violet light with lavender pills",
            background_type="gradient",
            background_from="#18162E",
            background_to="#48366D",
            text="#FCF6FF",
            button_bg="#EAD4FF",
            button_text="#2B1C42",
            accent="#C885D9",
            button_style="soft-shadow",
            button_radius="full",
            font="fraunces",
            pattern="halo",
            free=True,
        ),
        ThemePreset(
            id="signal-print",
            name="Signal Print",
            mood="Electric ink and hard-edged cards",
            background_type="solid",
            background_from="#2C1451",
            background_to=None,
            text="#FFF6FD",
            button_bg="#FF84C7",
            button_text="#2C1451",
            accent="#FFC85E",
            button_style="hard-shadow",
            button_radius="none",
            font="sora",
            pattern="stripes",
            free=True,
        ),
        ThemePreset(
            id="porcelain",
            name="Porcelain",
            mood="Quiet ivory and fine blue outlines",
            background_type="solid",
            background_from="#F9F5ED",
            background_to=None,
            text="#232B44",
            button_bg="#F9F5ED",
            button_text="#2B3A65",
            accent="#7589B9",
            button_style="outline",
            button_radius="md",
            font="fraunces",
            pattern="none",
            free=True,
        ),
        ThemePreset(
            id="juniper-press",
            name="Juniper Press",
            mood="Botanical green with a printed dot grid",
            background_type="solid",
            background_from="#19392E",
            background_to=None,
            text="#F4FAE3",
            button_bg="#DBEEA1",
            button_text="#213924",
            accent="#ABC67A",
            button_style="filled",
            button_radius="sm",
            font="dm-sans",
            pattern="dots",
            free=True,
        ),
        ThemePreset(
            id="ember-room",
            name="Ember Room",
            mood="Warm red light and rounded apricot cards",
            background_type="gradient",
            background_from="#2D1017",
            background_to="#79301F",
            text="#FFF4E8",
            button_bg="#FFC395",
            button_text="#461D14",
            accent="#F67851",
            button_style="soft-shadow",
            button_radius="md",
            font="plus-jakarta-sans",
            pattern="halo",
            free=True,
        ),
    )
}

#: The presets a free account may publish with (DESIGN_PLAN.md 5).
FREE_PRESET_IDS: frozenset[str] = frozenset(
    preset.id for preset in PRESETS.values() if preset.free
)


# --- Request shapes -------------------------------------------------------


def _check_hex(value: str | None) -> str | None:
    if value is None:
        return None

    if not isinstance(value, str) or not _HEX_PATTERN.match(value):
        raise ValueError("Colors must be six digit hex values, for example #0F172A.")

    return value.upper()


class BackgroundOverride(BaseModel):
    """A creator supplied background, replacing the preset's."""

    model_config = ConfigDict(
        extra="forbid",
        populate_by_name=True,
        serialize_by_alias=True,
    )

    type: BackgroundType = "solid"
    from_color: str = Field(alias="from", json_schema_extra=_HEX_SCHEMA_EXTRA)
    to: str | None = Field(default=None, json_schema_extra=_HEX_SCHEMA_EXTRA)

    @field_validator("from_color", "to")
    @classmethod
    def check_hex(cls, value: str | None) -> str | None:
        return _check_hex(value)

    @model_validator(mode="after")
    def check_gradient(self) -> "BackgroundOverride":
        if self.type == "gradient" and not self.to:
            raise ValueError("A gradient background needs both from and to.")

        return self


class ButtonOverride(BaseModel):
    """Button shape overrides. ``None`` keeps the preset's value."""

    model_config = ConfigDict(extra="forbid")

    style: ButtonStyle | None = None
    radius: ButtonRadius | None = None
    shadow: Literal["none", "soft", "hard"] | None = None


class ColorOverride(BaseModel):
    """Colour overrides. ``None`` keeps the preset's token."""

    model_config = ConfigDict(extra="forbid")

    bg: str | None = Field(default=None, json_schema_extra=_HEX_SCHEMA_EXTRA)
    button_bg: str | None = Field(default=None, json_schema_extra=_HEX_SCHEMA_EXTRA)
    button_text: str | None = Field(default=None, json_schema_extra=_HEX_SCHEMA_EXTRA)
    text: str | None = Field(default=None, json_schema_extra=_HEX_SCHEMA_EXTRA)
    accent: str | None = Field(default=None, json_schema_extra=_HEX_SCHEMA_EXTRA)

    @field_validator("bg", "button_bg", "button_text", "text", "accent")
    @classmethod
    def check_hex(cls, value: str | None) -> str | None:
        return _check_hex(value)


class ThemeOverrides(BaseModel):
    """The optional half of a theme document (BIO_PAGES.md 3.1)."""

    model_config = ConfigDict(extra="forbid")

    background: BackgroundOverride | None = None
    button: ButtonOverride | None = None
    colors: ColorOverride | None = None
    font: FontName | None = None
    show_badge: bool | None = None


class BioTheme(BaseModel):
    """A stored theme: a preset id plus optional overrides."""

    model_config = ConfigDict(extra="forbid")

    preset: str = Field(default=DEFAULT_THEME_PRESET, max_length=40)
    overrides: ThemeOverrides = Field(default_factory=ThemeOverrides)

    @field_validator("preset")
    @classmethod
    def check_preset(cls, value: str) -> str:
        if value not in PRESETS:
            raise ValueError(f"Unknown theme preset: {value}.")

        return value

    @field_validator("overrides")
    @classmethod
    def check_size(cls, value: ThemeOverrides) -> ThemeOverrides:
        if len(json.dumps(value.model_dump(by_alias=True, exclude_none=True))) > (
            MAX_THEME_OVERRIDES_BYTES
        ):
            raise ValueError(
                f"Theme overrides must stay under {MAX_THEME_OVERRIDES_BYTES} bytes."
            )

        return value

    def to_storage(self) -> dict[str, Any]:
        """Return the JSON document to persist.

        Aliases are applied so the stored shape matches the wire format,
        and unset tokens are dropped instead of being stored as nulls.
        ``overrides`` is always present, so a client never has to guess
        whether the key is missing or empty.
        """
        return {
            "preset": self.preset,
            "overrides": self.overrides.model_dump(
                by_alias=True,
                exclude_none=True,
            ),
        }

    @model_serializer(mode="plain")
    def _serialize(self) -> dict[str, Any]:
        """Emit the stored shape on the wire, so both sides agree."""
        return self.to_storage()


# --- Resolution -----------------------------------------------------------


@dataclass(frozen=True)
class ResolvedTheme:
    """The final token set the renderer consumes."""

    preset: str
    background_type: BackgroundType
    background_from: str
    background_to: str | None
    pattern: BackgroundPattern
    text: str
    button_bg: str
    button_text: str
    accent: str
    button_style: ButtonStyle
    button_radius: ButtonRadius
    font: FontName

    def css_variables(self) -> dict[str, str]:
        """Map the tokens onto the shared custom properties."""
        variables = {
            "--lp-bg": self.background_from,
            "--lp-text": self.text,
            "--lp-btn-bg": self.button_bg,
            "--lp-btn-text": self.button_text,
            "--lp-accent": self.accent,
            "--lp-radius": _RADIUS_VALUES[self.button_radius],
            "--lp-bg-image": (
                f"linear-gradient(160deg, {self.background_from}, {self.background_to})"
                if self.background_type == "gradient"
                else "none"
            ),
        }

        return variables


_RADIUS_VALUES = {
    "none": "0px",
    "sm": "8px",
    "md": "12px",
    "full": "999px",
}


def resolve_theme(theme: BioTheme) -> ResolvedTheme:
    """Combine a preset with its overrides into the final tokens."""
    preset = PRESETS[theme.preset]
    overrides = theme.overrides

    background_type: BackgroundType = preset.background_type
    background_from = preset.background_from
    background_to = preset.background_to
    text = preset.text
    button_bg = preset.button_bg
    button_text = preset.button_text
    accent = preset.accent
    button_style = preset.button_style
    button_radius = preset.button_radius
    font = preset.font

    if overrides.background is not None:
        background_type = overrides.background.type
        background_from = overrides.background.from_color
        background_to = overrides.background.to

    if overrides.colors is not None:
        colors = overrides.colors

        if colors.bg is not None:
            # Picking one background colour means a solid background.
            background_type = "solid"
            background_from = colors.bg
            background_to = None

        text = colors.text or text
        button_bg = colors.button_bg or button_bg
        button_text = colors.button_text or button_text
        accent = colors.accent or accent

    if overrides.button is not None:
        button_style = overrides.button.style or button_style
        button_radius = overrides.button.radius or button_radius

    if overrides.font is not None:
        font = overrides.font

    return ResolvedTheme(
        preset=preset.id,
        background_type=background_type,
        background_from=background_from,
        background_to=background_to,
        pattern=preset.pattern,
        text=text,
        button_bg=button_bg,
        button_text=button_text,
        accent=accent,
        button_style=button_style,
        button_radius=button_radius,
        font=font,
    )


# --- Contrast -------------------------------------------------------------


def _relative_luminance(hex_color: str) -> float:
    """WCAG relative luminance of a #RRGGBB colour."""
    value = hex_color.lstrip("#")
    channels = [int(value[index : index + 2], 16) / 255 for index in (0, 2, 4)]

    def linear(channel: float) -> float:
        if channel <= 0.04045:
            return channel / 12.92

        return ((channel + 0.055) / 1.055) ** 2.4

    red, green, blue = (linear(channel) for channel in channels)

    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast_ratio(first: str, second: str) -> float:
    """WCAG contrast ratio between two colours, from 1 to 21."""
    first_luminance = _relative_luminance(first)
    second_luminance = _relative_luminance(second)
    lighter = max(first_luminance, second_luminance)
    darker = min(first_luminance, second_luminance)

    return (lighter + 0.05) / (darker + 0.05)


def contrast_failures(theme: ResolvedTheme) -> list[str]:
    """Return one message per pair that misses the AA floor."""
    background_stops = [theme.background_from]

    if theme.background_type == "gradient" and theme.background_to:
        background_stops.append(theme.background_to)

    failures: list[str] = []

    for stop in background_stops:
        ratio = contrast_ratio(theme.text, stop)

        if ratio < MIN_CONTRAST_RATIO:
            failures.append(
                f"Text {theme.text} on background {stop} is {ratio:.1f}:1; "
                f"AA needs {MIN_CONTRAST_RATIO}:1."
            )

    button_ratio = contrast_ratio(theme.button_text, theme.button_bg)

    if button_ratio < MIN_CONTRAST_RATIO:
        failures.append(
            f"Button text {theme.button_text} on {theme.button_bg} is "
            f"{button_ratio:.1f}:1; AA needs {MIN_CONTRAST_RATIO}:1."
        )

    return failures


def validate_theme(theme: BioTheme, plan: str) -> ResolvedTheme:
    """Validate a theme for one creator's plan and return its tokens.

    Raises ``ThemeNotAllowed`` when the plan does not include the preset or
    overrides, and ``ThemeContrastError`` when the result would be
    unreadable. The schema already rejects unknown presets and tokens.
    """
    overrides_used = bool(
        theme.overrides.model_dump(by_alias=True, exclude_none=True)
    )

    if plan not in PAID_PLANS:
        if theme.preset not in FREE_PRESET_IDS:
            raise ThemeNotAllowed(
                "That theme is part of a paid plan. "
                f"Free pages use: {', '.join(sorted(FREE_PRESET_IDS))}."
            )

        if overrides_used:
            raise ThemeNotAllowed(
                "Theme overrides are part of a paid plan."
            )

    resolved = resolve_theme(theme)
    failures = contrast_failures(resolved)

    if failures:
        raise ThemeContrastError(" ".join(failures))

    return resolved


# --- Gallery and shared schema --------------------------------------------


def _preset_document(preset: ThemePreset) -> dict[str, Any]:
    """The preset as the gallery and the renderer consume it."""
    theme = BioTheme(preset=preset.id)

    return {
        "id": preset.id,
        "name": preset.name,
        "mood": preset.mood,
        "free": preset.free,
        "background": {
            "type": preset.background_type,
            "from": preset.background_from,
            "to": preset.background_to,
            "pattern": preset.pattern,
        },
        "text": preset.text,
        "button": {
            "style": preset.button_style,
            "radius": preset.button_radius,
            "bg": preset.button_bg,
            "text": preset.button_text,
        },
        "accent": preset.accent,
        "font": preset.font,
        "css_variables": resolve_theme(theme).css_variables(),
    }


def preset_catalogue() -> list[dict[str, Any]]:
    """Every preset in display order, with resolved tokens for previews."""
    return [_preset_document(preset) for preset in PRESETS.values()]


def theme_json_schema() -> dict[str, Any]:
    """The theme document as a JSON Schema.

    This is the single definition both validators are built from: the
    committed ``web/src/lib/theme.schema.json`` is this document, the zod
    mirror in the web app reads its enums, and a test fails when the two
    drift apart (TASK-BIO-03).
    """
    schema = BioTheme.model_json_schema(mode="validation")

    # ``preset`` is a plain string guarded by a validator, so the registry
    # stays the only list of presets. Publish that list as the enum the
    # client validator reads.
    schema["properties"]["preset"] = {
        "type": "string",
        "enum": list(PRESETS),
        "default": DEFAULT_THEME_PRESET,
        "title": "Preset",
    }

    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "https://linkpulse.app/schemas/bio-theme.json",
        **schema,
        "title": "Bio page theme",
    }
