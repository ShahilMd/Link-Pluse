"""Destination classification against the adapter registry."""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache

from app.deeplink.registry import Adapter, enabled_adapters

#: The alphabet Instagram uses for post short codes.
INSTAGRAM_ALPHABET = (
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
)


@dataclass(frozen=True)
class AdapterMatch:
    """A destination that a known platform can open in its own app."""

    platform: str
    display_name: str
    content_type: str
    ios_scheme: str | None
    android_package: str | None
    values: dict[str, str]


def instagram_shortcode_to_media_id(shortcode: str) -> str:
    """Convert an Instagram post short code into its numeric media id.

    The short code is a base64 style encoding of the media id over the
    Instagram alphabet. The numeric id is what ``instagram://media?id=``
    expects.
    """
    media_id = 0

    for character in shortcode:
        media_id = media_id * 64 + INSTAGRAM_ALPHABET.index(character)

    return str(media_id)


def instagram_media_id_to_shortcode(media_id: int) -> str:
    """Convert a numeric Instagram media id back into its short code."""
    if media_id == 0:
        return ""

    alphabet = INSTAGRAM_ALPHABET
    shortcode = ""

    while media_id > 0:
        media_id, remainder = divmod(media_id, 64)
        shortcode = alphabet[remainder] + shortcode

    return shortcode


#: Named derivations an adapter can request in its ``derive`` mapping.
DERIVATIONS = {
    "instagram_media_id": lambda values: instagram_shortcode_to_media_id(
        values["shortcode"]
    ),
}


@lru_cache(maxsize=None)
def _compiled_pattern(pattern: str) -> re.Pattern[str]:
    return re.compile(pattern, re.IGNORECASE)


def _derive(target, values: dict[str, str]) -> dict[str, str]:
    """Apply the target's derivations to the matched values."""
    derived = dict(values)

    for name, derivation in target.derive.items():
        function = DERIVATIONS.get(derivation)

        if function is None:
            continue

        try:
            derived[name] = function(derived)
        except (KeyError, ValueError):
            # A derivation that cannot be applied means the target does not
            # really match this URL.
            return {}

    return derived


def classify(url: str) -> AdapterMatch | None:
    """Return the adapter match for a destination, or None when unknown."""
    for adapter in enabled_adapters():
        for target in adapter.targets:
            match = _compiled_pattern(target.pattern).match(url)

            if not match:
                continue

            values = _derive(target, match.groupdict())

            if not values:
                continue

            ios_scheme = target.ios_scheme

            if ios_scheme:
                try:
                    ios_scheme = ios_scheme.format(**values)
                except (KeyError, IndexError):
                    ios_scheme = None

            return AdapterMatch(
                platform=adapter.platform,
                display_name=adapter.display_name,
                content_type=target.content_type,
                ios_scheme=ios_scheme,
                android_package=adapter.android_package,
                values=values,
            )

    return None
