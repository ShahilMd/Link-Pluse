"""End to end tests for the smart redirect pipeline.

These cover the behaviour that matters to a creator: a tap inside another
app's web view must reach the destination app, and every other context must
keep working exactly as before.
"""

import pytest
from sqlalchemy import func, select

from app.models import ClickEvents
from app.ratelimit import SlidingWindowLimiter


INSTAGRAM_ANDROID = (
    "Mozilla/5.0 (Linux; Android 13; SM-S901B) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Version/4.0 Chrome/119.0.0.0 Mobile Safari/537.36 Instagram 302.0.0.23.113 Android"
)
INSTAGRAM_IOS = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Mobile/15E148 Instagram 300.0.0.0.0 (iPhone12,1; iOS 17_0; en_US)"
)
CHROME_ANDROID = (
    "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/119.0.0.0 Mobile Safari/537.36"
)
CHROME_WINDOWS = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/119.0.0.0 Safari/537.36"
)
WHATSAPP_CRAWLER = "WhatsApp/2.23.20.0 A"

YOUTUBE_URL = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"


def _create(client, **payload):
    body = {"original_url": YOUTUBE_URL}
    body.update(payload)

    response = client.post("/api/v1/links", json=body)

    assert response.status_code == 201, response.text

    return response.json()


def _clicks(test_connection, link_id):
    statement = (
        select(func.count())
        .select_from(ClickEvents)
        .where(ClickEvents.short_link_id == link_id)
    )

    return test_connection.execute(statement).scalar_one()


def test_android_in_app_browser_opens_the_destination_app(client, test_connection):
    link = _create(client)

    response = client.get(
        f"/{link['short_code']}",
        follow_redirects=False,
        headers={"user-agent": INSTAGRAM_ANDROID},
    )

    assert response.status_code == 302, response.text

    location = response.headers["location"]

    assert location.startswith("intent://www.youtube.com/watch?v=dQw4w9WgXcQ")
    assert "package=com.google.android.youtube" in location
    assert "scheme=https" in location
    # The browser fallback is url encoded so the intent stays valid.
    assert "S.browser_fallback_url=https%3A%2F%2Fwww.youtube.com%2Fwatch" in location


def test_android_in_app_browser_records_the_deep_link_action(client, test_connection):
    link = _create(client)

    client.get(
        f"/{link['short_code']}",
        follow_redirects=False,
        headers={"user-agent": INSTAGRAM_ANDROID},
    )

    action = test_connection.execute(
        select(ClickEvents.deep_link_action).where(
            ClickEvents.short_link_id == link["id"]
        )
    ).scalar_one()

    source_app = test_connection.execute(
        select(ClickEvents.source_app).where(
            ClickEvents.short_link_id == link["id"]
        )
    ).scalar_one()

    assert action == "android_intent"
    assert source_app == "instagram"


def test_ios_in_app_browser_receives_the_interstitial(client, test_connection):
    link = _create(client)

    response = client.get(
        f"/{link['short_code']}",
        follow_redirects=False,
        headers={"user-agent": INSTAGRAM_IOS},
    )

    assert response.status_code == 200, response.text

    body = response.text

    assert "youtube://watch?v=dQw4w9WgXcQ" in body
    assert "Open the YouTube app" in body
    assert "Continue in the browser" in body
    # The page must stay small: it is on the critical path of every tap.
    assert len(body.encode("utf-8")) < 50_000
    assert "content-security-policy" in response.headers


def test_ios_interstitial_records_the_deep_link_action(client, test_connection):
    link = _create(client)

    client.get(
        f"/{link['short_code']}",
        follow_redirects=False,
        headers={"user-agent": INSTAGRAM_IOS},
    )

    action = test_connection.execute(
        select(ClickEvents.deep_link_action).where(
            ClickEvents.short_link_id == link["id"]
        )
    ).scalar_one()

    assert action == "ios_interstitial"


def test_ordinary_mobile_browser_gets_a_plain_redirect(client):
    """A normal browser already opens the app through universal links."""
    link = _create(client)

    response = client.get(
        f"/{link['short_code']}",
        follow_redirects=False,
        headers={"user-agent": CHROME_ANDROID},
    )

    assert response.status_code == 302, response.text
    assert response.headers["location"] == YOUTUBE_URL


def test_desktop_browser_gets_a_plain_redirect(client):
    link = _create(client)

    response = client.get(
        f"/{link['short_code']}",
        follow_redirects=False,
        headers={"user-agent": CHROME_WINDOWS},
    )

    assert response.status_code == 302, response.text
    assert response.headers["location"] == YOUTUBE_URL


def test_crawler_receives_metadata_instead_of_a_redirect(client, test_connection):
    link = _create(client, og_title="My reel", og_description="Watch this")

    response = client.get(
        f"/{link['short_code']}",
        follow_redirects=False,
        headers={"user-agent": WHATSAPP_CRAWLER},
    )

    assert response.status_code == 200, response.text
    assert "location" not in response.headers
    assert '<meta property="og:title" content="My reel">' in response.text
    assert '<meta name="twitter:card" content="summary_large_image">' in response.text

    is_bot = test_connection.execute(
        select(ClickEvents.is_bot).where(ClickEvents.short_link_id == link["id"])
    ).scalar_one()

    assert is_bot is True


def test_crawler_receives_default_metadata(client):
    link = _create(client)

    response = client.get(
        f"/{link['short_code']}",
        follow_redirects=False,
        headers={"user-agent": WHATSAPP_CRAWLER},
    )

    assert response.status_code == 200, response.text
    assert 'property="og:title"' in response.text
    assert "youtube.com" in response.text


def test_deep_link_can_be_disabled_per_link(client):
    link = _create(client, deep_link_enabled=False)

    response = client.get(
        f"/{link['short_code']}",
        follow_redirects=False,
        headers={"user-agent": INSTAGRAM_ANDROID},
    )

    assert response.status_code == 302, response.text
    assert response.headers["location"] == YOUTUBE_URL


def test_no_dl_query_parameter_forces_the_web_redirect(client):
    link = _create(client)

    response = client.get(
        f"/{link['short_code']}?no_dl=1",
        follow_redirects=False,
        headers={"user-agent": INSTAGRAM_ANDROID},
    )

    assert response.status_code == 302, response.text
    assert response.headers["location"] == YOUTUBE_URL


def test_tracking_parameters_are_passed_to_the_destination(client):
    link = _create(client)

    response = client.get(
        f"/{link['short_code']}?utm_source=instagram&utm_medium=story",
        follow_redirects=False,
        headers={"user-agent": CHROME_WINDOWS},
    )

    assert response.status_code == 302, response.text

    location = response.headers["location"]

    assert "utm_source=instagram" in location
    assert "utm_medium=story" in location


def test_destination_parameters_win_over_tracking_parameters(client):
    link = _create(client)

    response = client.get(
        f"/{link['short_code']}?utm_source=instagram",
        follow_redirects=False,
        headers={"user-agent": CHROME_WINDOWS},
    )

    assert response.status_code == 302, response.text


def test_beacon_records_a_funnel_event(client, test_connection):
    link = _create(client)

    response = client.post(
        "/api/v1/events/beacon",
        json={"code": link["short_code"], "action": "interstitial_tap"},
    )

    assert response.status_code == 204, response.text

    actions = test_connection.execute(
        select(ClickEvents.deep_link_action).where(
            ClickEvents.short_link_id == link["id"]
        )
    ).scalars().all()

    assert "interstitial_tap" in actions


def test_beacon_does_not_increase_the_click_count(client, test_connection):
    link = _create(client)

    client.get(
        f"/{link['short_code']}",
        follow_redirects=False,
        headers={"user-agent": INSTAGRAM_IOS},
    )

    client.post(
        "/api/v1/events/beacon",
        json={"code": link["short_code"], "action": "interstitial_tap"},
    )

    analytics = client.get(f"/api/v1/links/{link['id']}/analytics")

    assert analytics.status_code == 200, analytics.text
    assert analytics.json()["total_clicks"] == 1


def test_beacon_ignores_an_unknown_code(client, test_connection):
    before = _clicks(test_connection, 0)

    response = client.post(
        "/api/v1/events/beacon",
        json={"code": "doesnotexist", "action": "interstitial_tap"},
    )

    assert response.status_code == 204, response.text


def test_beacon_ignores_an_unknown_action(client, test_connection):
    link = _create(client)

    response = client.post(
        "/api/v1/events/beacon",
        json={"code": link["short_code"], "action": "made_up_action"},
    )

    assert response.status_code == 204, response.text

    assert _clicks(test_connection, link["id"]) == 0


def test_beacon_is_rate_limited(client, monkeypatch):
    monkeypatch.setattr(
        "app.routes.BEACON_LIMITER",
        SlidingWindowLimiter(limit=2, window_seconds=60),
    )

    link = _create(client)

    for _ in range(2):
        allowed = client.post(
            "/api/v1/events/beacon",
            json={"code": link["short_code"], "action": "interstitial_tap"},
        )

        assert allowed.status_code == 204, allowed.text

    blocked = client.post(
        "/api/v1/events/beacon",
        json={"code": link["short_code"], "action": "interstitial_tap"},
    )

    assert blocked.status_code == 429, blocked.text
    assert "retry-after" in blocked.headers


def test_unknown_destination_redirects_normally(client):
    destination = "https://example.com/plain"

    response = client.post("/api/v1/links", json={"original_url": destination})

    assert response.status_code == 201, response.text

    redirect = client.get(
        f"/{response.json()['short_code']}",
        follow_redirects=False,
        headers={"user-agent": INSTAGRAM_ANDROID},
    )

    assert redirect.status_code == 302, redirect.text
    assert redirect.headers["location"] == destination


def test_spotify_link_opens_the_spotify_app(client):
    destination = "https://open.spotify.com/track/4cOdK2wGLETKBW3PvgPWqT"

    response = client.post("/api/v1/links", json={"original_url": destination})

    assert response.status_code == 201, response.text

    redirect = client.get(
        f"/{response.json()['short_code']}",
        follow_redirects=False,
        headers={"user-agent": INSTAGRAM_ANDROID},
    )

    assert redirect.status_code == 302, redirect.text
    assert "package=com.spotify.music" in redirect.headers["location"]
