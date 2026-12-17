"""The bio theme registry: presets, the AA gate, plan gating and the schema.

The gallery is data, so these tests check the data itself: every preset is
readable, the free tier is the one DESIGN_PLAN.md promises, and a creator
cannot save a theme their plan does not include.
"""

import json
from pathlib import Path

import pytest
from sqlalchemy import text

from app.themes import (
    FREE_PRESET_IDS,
    MIN_CONTRAST_RATIO,
    PRESETS,
    BioTheme,
    contrast_failures,
    contrast_ratio,
    resolve_theme,
    theme_json_schema,
)

SCHEMA_PATH = (
    Path(__file__).resolve().parents[1] / "schemas/bio-theme.schema.json"
)

#: DESIGN_PLAN.md section 5, in gallery order.
DESIGN_PRESETS = [
    "midnight",
    "paper",
    "sunset-pop",
    "mint-fresh",
    "mono",
    "ocean",
    "candy",
    "forest",
    "electric",
    "royal",
    "clay-studio",
    "voltage",
    "blue-hour",
    "lavender-haze",
    "prism-tide",
    "afterlight",
    "signal-print",
    "porcelain",
    "juniper-press",
    "ember-room",
]

#: DESIGN_PLAN.md section 5: the free tier.
DESIGN_FREE_PRESETS = {
    "paper", "midnight", "mint-fresh", "mono",
    "clay-studio", "voltage", "blue-hour", "lavender-haze",
    "prism-tide", "afterlight", "signal-print",
    "porcelain", "juniper-press", "ember-room",
}


def _claim(client, username="shahil", **fields):
    return client.put(
        "/api/v1/bio/profile",
        json={"username": username, **fields},
    )


def _make_paid(test_connection, *, plan="creator", auth_user_id="auth-user-1"):
    """Move the signed in creator onto a paid plan."""
    test_connection.execute(
        text("UPDATE users SET plan = :plan WHERE auth_user_id = :auth_user_id"),
        {"plan": plan, "auth_user_id": auth_user_id},
    )


# --- Registry -------------------------------------------------------------


def test_the_gallery_ships_the_design_presets():
    assert list(PRESETS) == DESIGN_PRESETS
    assert len(PRESETS) == 20

    names = {preset.id: preset.name for preset in PRESETS.values()}

    assert names["sunset-pop"] == "Sunset Pop"
    assert names["mint-fresh"] == "Mint Fresh"


def test_the_free_tier_matches_the_design_plan():
    assert FREE_PRESET_IDS == DESIGN_FREE_PRESETS


@pytest.mark.parametrize("preset_id", DESIGN_PRESETS)
def test_every_preset_passes_the_aa_floor(preset_id):
    """Text and button labels must clear 4.5:1 on every background stop."""
    resolved = resolve_theme(BioTheme(preset=preset_id))

    assert contrast_failures(resolved) == []

    stops = [resolved.background_from]

    if resolved.background_type == "gradient" and resolved.background_to:
        stops.append(resolved.background_to)

    for stop in stops:
        assert contrast_ratio(resolved.text, stop) >= MIN_CONTRAST_RATIO

    assert (
        contrast_ratio(resolved.button_text, resolved.button_bg)
        >= MIN_CONTRAST_RATIO
    )


def test_the_default_theme_is_midnight():
    assert BioTheme().preset == "midnight"
    assert BioTheme().to_storage() == {"preset": "midnight", "overrides": {}}


# --- Gallery endpoint -----------------------------------------------------


def test_the_gallery_endpoint_is_public(anonymous_client):
    response = anonymous_client.get("/api/v1/bio/themes")

    assert response.status_code == 200, response.text

    gallery = response.json()

    assert [preset["id"] for preset in gallery] == DESIGN_PRESETS
    assert {preset["id"] for preset in gallery if preset["free"]} == (
        DESIGN_FREE_PRESETS
    )

    midnight = gallery[0]

    assert midnight["name"] == "Midnight"
    assert midnight["background"]["type"] == "gradient"
    assert midnight["background"]["from"] == "#0F172A"
    assert midnight["button"]["radius"] == "full"
    assert midnight["css_variables"]["--lp-bg"] == "#0F172A"


# --- Plan gating ----------------------------------------------------------


def test_a_paid_preset_is_locked_on_the_free_plan(client):
    response = _claim(client, theme={"preset": "royal"})

    assert response.status_code == 403, response.text
    # A rejected first save creates nothing.
    assert client.get("/api/v1/bio/profile").status_code == 404


def test_overrides_are_locked_on_the_free_plan(client):
    response = _claim(
        client,
        theme={
            "preset": "midnight",
            "overrides": {"colors": {"text": "#FFFFFF"}},
        },
    )

    assert response.status_code == 403, response.text
    assert client.get("/api/v1/bio/profile").status_code == 404


@pytest.mark.parametrize("preset_id", sorted(DESIGN_FREE_PRESETS))
def test_a_free_preset_is_accepted_on_the_free_plan(client, preset_id):
    response = _claim(client, theme={"preset": preset_id})

    assert response.status_code == 201, response.text
    assert response.json()["theme"] == {"preset": preset_id, "overrides": {}}


def test_a_paid_plan_can_use_every_preset(client, test_connection):
    assert _claim(client).status_code == 201

    _make_paid(test_connection)

    for preset_id in DESIGN_PRESETS:
        response = client.put(
            "/api/v1/bio/profile",
            json={"theme": {"preset": preset_id}},
        )

        assert response.status_code == 200, (preset_id, response.text)
        assert response.json()["theme"]["preset"] == preset_id


def test_a_downgraded_page_keeps_its_look_and_still_saves(client, test_connection):
    """Reads are never gated: a paid theme survives a move to the free tier."""
    _claim(client)
    _make_paid(test_connection)

    assert client.put(
        "/api/v1/bio/profile",
        json={"theme": {"preset": "royal"}},
    ).status_code == 200

    _make_paid(test_connection, plan="free")

    assert client.get("/api/v1/bio/profile").json()["theme"] == {
        "preset": "royal",
        "overrides": {},
    }

    # Saving an unrelated field must not trip the theme gate.
    response = client.put("/api/v1/bio/profile", json={"display_name": "Shahil"})

    assert response.status_code == 200, response.text
    assert response.json()["theme"]["preset"] == "royal"


def test_a_locked_theme_leaves_the_stored_one_alone(client, test_connection):
    assert _claim(client, theme={"preset": "mono"}).status_code == 201

    response = client.put(
        "/api/v1/bio/profile",
        json={"theme": {"preset": "electric"}},
    )

    assert response.status_code == 403, response.text
    assert client.get("/api/v1/bio/profile").json()["theme"] == {
        "preset": "mono",
        "overrides": {},
    }


# --- Validation -----------------------------------------------------------


def test_an_unknown_preset_is_rejected(client):
    response = _claim(client, theme={"preset": "vaporwave"})

    assert response.status_code == 422, response.text
    assert response.json()["detail"][0]["loc"][-1] == "preset"


def test_an_unknown_override_token_is_rejected(client, test_connection):
    _claim(client)
    _make_paid(test_connection)

    response = client.put(
        "/api/v1/bio/profile",
        json={
            "theme": {
                "preset": "midnight",
                "overrides": {"colors": {"border": "#FFFFFF"}},
            }
        },
    )

    assert response.status_code == 422, response.text

    error = response.json()["detail"][0]

    assert "theme" in error["loc"]
    assert error["type"] == "extra_forbidden"


@pytest.mark.parametrize(
    "color",
    ["#FFF", "red", "#GGGGGG", "#0f172a0f"],
)
def test_a_colour_must_be_six_digit_hex(client, test_connection, color):
    _claim(client)
    _make_paid(test_connection)

    response = client.put(
        "/api/v1/bio/profile",
        json={
            "theme": {
                "preset": "midnight",
                "overrides": {"colors": {"text": color}},
            }
        },
    )

    assert response.status_code == 422, (color, response.text)


def test_a_gradient_needs_both_stops(client, test_connection):
    _claim(client)
    _make_paid(test_connection)

    response = client.put(
        "/api/v1/bio/profile",
        json={
            "theme": {
                "preset": "midnight",
                "overrides": {
                    "background": {"type": "gradient", "from": "#0F172A"}
                },
            }
        },
    )

    assert response.status_code == 422, response.text


def test_an_override_that_breaks_contrast_is_rejected(client, test_connection):
    """A custom colour pair below AA is refused, with the ratio in the reply."""
    _claim(client)
    _make_paid(test_connection)

    response = client.put(
        "/api/v1/bio/profile",
        json={
            "theme": {
                "preset": "paper",
                "overrides": {"colors": {"text": "#F7F5F1"}},
            }
        },
    )

    assert response.status_code == 422, response.text
    assert "AA needs 4.5:1" in response.json()["detail"]


def test_a_valid_override_is_stored_and_returned(client, test_connection):
    _claim(client)
    _make_paid(test_connection)

    response = client.put(
        "/api/v1/bio/profile",
        json={
            "theme": {
                "preset": "midnight",
                "overrides": {
                    "background": {
                        "type": "gradient",
                        "from": "#0B1020",
                        "to": "#20204A",
                    },
                    "button": {"style": "soft-shadow", "radius": "md"},
                    "colors": {"text": "#F4F6FB", "accent": "#8B73FF"},
                    "font": "sora",
                },
            }
        },
    )

    assert response.status_code == 200, response.text

    theme = response.json()["theme"]

    # Aliases and no nulls: the wire shape is the stored shape.
    assert theme["overrides"]["background"] == {
        "type": "gradient",
        "from": "#0B1020",
        "to": "#20204A",
    }
    assert theme["overrides"]["colors"] == {
        "text": "#F4F6FB",
        "accent": "#8B73FF",
    }
    assert theme["overrides"]["font"] == "sora"
    assert "bg" not in theme["overrides"]["colors"]

    assert client.get("/api/v1/bio/profile").json()["theme"] == theme


def test_colours_are_stored_in_one_case(client, test_connection):
    _claim(client)
    _make_paid(test_connection)

    response = client.put(
        "/api/v1/bio/profile",
        json={
            "theme": {
                "preset": "paper",
                "overrides": {"colors": {"text": "#101820"}},
            }
        },
    )

    assert response.status_code == 200, response.text
    assert response.json()["theme"]["overrides"]["colors"] == {"text": "#101820"}

    # Lowercase input is normalised, so a colour has one stored spelling.
    response = client.put(
        "/api/v1/bio/profile",
        json={
            "theme": {
                "preset": "paper",
                "overrides": {"colors": {"text": "#10181f"}},
            }
        },
    )

    assert response.status_code == 200, response.text
    assert response.json()["theme"]["overrides"]["colors"] == {"text": "#10181F"}


def test_the_resolved_theme_feeds_the_css_variables():
    resolved = resolve_theme(
        BioTheme(
            preset="paper",
            overrides={"colors": {"bg": "#101010", "text": "#FFFFFF"}},
        )
    )

    variables = resolved.css_variables()

    assert variables["--lp-bg"] == "#101010"
    assert variables["--lp-text"] == "#FFFFFF"
    assert variables["--lp-bg-image"] == "none"


# --- The shared schema ----------------------------------------------------


def test_the_committed_json_schema_is_not_stale():
    """`uv run poe theme-schema` is the only way the artifact changes."""
    committed = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))

    assert committed == theme_json_schema(), (
        "schemas/bio-theme.schema.json is stale; run `uv run poe theme-schema`"
    )


def test_the_committed_schema_carries_every_preset():
    committed = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))

    assert committed["properties"]["preset"]["enum"] == DESIGN_PRESETS
    assert committed["$defs"]["ColorOverride"]["properties"]["bg"]["pattern"] == (
        "^#[0-9a-fA-F]{6}$"
    )
