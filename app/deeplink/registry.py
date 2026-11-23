"""Deep link platform adapters.

The adapter registry is data, not code: third party apps change their URL
schemes without notice, so a rule change must be shippable without a
database migration or a code release.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, Field

ADAPTERS_FILE = Path(__file__).parent / "adapters.json"


class Target(BaseModel):
    """One way of recognising a destination on a platform."""

    pattern: str
    content_type: str
    ios_scheme: str | None = None
    derive: dict[str, str] = Field(default_factory=dict)


class Adapter(BaseModel):
    """A platform LinkPulse knows how to open in its own app."""

    platform: str
    display_name: str
    priority: int = 100
    enabled: bool = True
    android_package: str | None = None
    targets: list[Target] = Field(default_factory=list)
    derive: dict[str, str] = Field(default_factory=dict)
    comment: str | None = None


class Registry(BaseModel):
    version: int = 1
    adapters: list[Adapter] = Field(default_factory=list)


@lru_cache(maxsize=1)
def get_registry() -> Registry:
    """Load and validate the adapter registry."""
    raw = json.loads(ADAPTERS_FILE.read_text(encoding="utf-8"))

    registry = Registry.model_validate(raw)

    # Lower priority number wins when two adapters could match.
    registry.adapters.sort(key=lambda adapter: (adapter.priority, adapter.platform))

    return registry


def enabled_adapters() -> list[Adapter]:
    """Return the adapters that are allowed to produce deep links."""
    return [adapter for adapter in get_registry().adapters if adapter.enabled]
