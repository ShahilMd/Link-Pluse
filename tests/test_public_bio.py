"""The public bio page: the readable page and the two visitor beacons.

The page is served without a token, so these tests act as an anonymous
visitor. What matters here is that a draft never leaks, a beacon never
reveals whether a page or block exists, and only parsed facts are stored.
"""

import pytest
from sqlalchemy import select, text

from app.models import BioPageEvent
from app.ratelimit import SlidingWindowLimiter

IPHONE_UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 "
    "Mobile/15E148 Safari/604.1"
)

INSTAGRAM_UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 "
    "Instagram 300.0.0.0"
)

CRAWLER_UA = "Twitterbot/1.0"


def _claim(client, username="shahil", **fields):
    response = client.put(
        "/api/v1/bio/profile",
        json={"username": username, **fields},
    )

    assert response.status_code == 201, response.text

    return response.json()


def _publish(client, username="shahil", **fields):
    _claim(client, username, **fields)

    response = client.put(
        "/api/v1/bio/profile",
        json={"status": "published", "display_name": "Shahil", "bio": "Hello"},
    )

    assert response.status_code == 200, response.text

    return response.json()


def _add(client, **body):
    response = client.post("/api/v1/bio/blocks", json=body)

    assert response.status_code == 201, response.text

    return response.json()


def _link(client, **body):
    return _add(
        client,
        type="link",
        title=body.pop("title", "My site"),
        url=body.pop("url", "https://example.com"),
        **body,
    )


def _events(test_connection, profile_id=None):
    statement = select(BioPageEvent).order_by(BioPageEvent.id)

    if profile_id is not None:
        statement = statement.where(BioPageEvent.bio_profile_id == profile_id)

    return list(test_connection.execute(statement).mappings())


def _public(client, username="shahil"):
    return client.get(f"/api/v1/public/bio/{username}")


# --- The page -------------------------------------------------------------


def test_a_published_page_is_readable_without_a_token(
    client,
    anonymous_client,
):
    profile = _publish(client)

    _link(client, title="First", url="https://example.com/first")
    _link(client, title="Second", url="https://example.com/second")

    response = _public(anonymous_client)

    assert response.status_code == 200, response.text

    body = response.json()

    assert body["username"] == "shahil"
    assert body["display_name"] == "Shahil"
    assert body["bio"] == "Hello"
    assert body["theme"]["preset"] == "midnight"
    assert body["theme"]["css_variables"]["--lp-bg"] == "#0F172A"
    assert [block["title"] for block in body["blocks"]] == ["First", "Second"]
    assert [block["href"] for block in body["blocks"]] == [
        "https://example.com/first",
        "https://example.com/second",
    ]
    assert body["theme"]["preset"] == profile["theme"]["preset"]

    # The renderer may be cached; a view is counted by the beacon instead.
    assert "s-maxage=60" in response.headers["cache-control"]


def test_invisible_blocks_never_reach_the_public_page(client, anonymous_client):
    _publish(client)

    _link(client, title="Visible")
    hidden = _link(client, title="Hidden")

    edit = client.patch(
        f"/api/v1/bio/blocks/{hidden['id']}",
        json={"is_visible": False},
    )

    assert edit.status_code == 200, edit.text

    body = _public(anonymous_client).json()

    assert [block["title"] for block in body["blocks"]] == ["Visible"]


def test_a_draft_page_is_not_public(client, anonymous_client):
    _claim(client, "shahil")

    response = _public(anonymous_client)

    assert response.status_code == 404
    assert "detail" in response.json()


def test_an_unknown_page_answers_the_same_404(client, anonymous_client):
    _publish(client, "taken_name")

    response = _public(anonymous_client, "somebody_else")

    assert response.status_code == 404
    # A draft and a free name must be indistinguishable to a visitor.
    assert response.json() == {"detail": "That page does not exist."}


def test_the_page_is_case_insensitive_and_reports_its_canonical_name(
    client,
    anonymous_client,
):
    _publish(client, "Shahil")

    response = _public(anonymous_client, "SHAHIL")

    assert response.status_code == 200, response.text
    assert response.json()["username"] == "shahil"


def test_a_smart_link_block_points_at_the_short_url(client, anonymous_client):
    _publish(client)

    link = client.post(
        "/api/v1/links",
        json={
            "original_url": "https://www.youtube.com/watch?v=abc",
            "og_title": "A video",
        },
    )

    assert link.status_code == 201, link.text

    created = link.json()

    _add(client, type="smart_link_ref", short_link_id=created["id"])
    _add(client, type="header", payload={"text": "Find me"})
    _add(client, type="divider")
    _add(
        client,
        type="social_icons",
    )

    body = _public(anonymous_client).json()

    blocks = body["blocks"]

    assert [block["type"] for block in blocks] == [
        "smart_link_ref",
        "header",
        "divider",
        "social_icons",
    ]
    assert blocks[0]["href"] == f"https://links.test/{created['short_code']}"
    assert blocks[0]["title"] == "A video"
    assert blocks[1]["payload"] == {"text": "Find me"}


def test_the_free_tier_carries_the_badge_and_paid_does_not(
    client,
    anonymous_client,
    test_connection,
):
    _publish(client)

    assert _public(anonymous_client).json()["show_badge"] is True

    test_connection.execute(
        text("UPDATE users SET plan = 'creator' WHERE auth_user_id = 'auth-user-1'")
    )

    assert _public(anonymous_client).json()["show_badge"] is False


    response = client.put(
        "/api/v1/bio/profile",
        json={"theme": {"preset": "midnight", "overrides": {"show_badge": True}}},
    )
    assert response.status_code == 200, response.text
    assert _public(anonymous_client).json()["show_badge"] is True


# --- Page views -----------------------------------------------------------


def test_a_view_records_only_parsed_facts(client, anonymous_client, test_connection):
    profile = _publish(client)

    response = anonymous_client.post(
        "/api/v1/public/bio/shahil/page-view",
        headers={
            "User-Agent": INSTAGRAM_UA,
            "Referer": "https://instagram.com/stories/abc?token=secret",
            "CF-IPCountry": "IN",
        },
    )

    assert response.status_code == 204, response.text

    events = _events(test_connection, profile["id"])

    assert len(events) == 1

    event = events[0]

    assert event.event_type == "page_view"
    assert event.block_id is None
    assert event.referrer_host == "instagram.com"
    assert event.device_type == "mobile"
    assert event.os == "ios"
    assert event.source_app == "instagram"
    assert event.country == "IN"
    assert event.is_bot is False


def test_a_crawler_view_is_flagged_as_a_bot(client, anonymous_client, test_connection):
    profile = _publish(client)

    response = anonymous_client.post(
        "/api/v1/public/bio/shahil/page-view",
        headers={"User-Agent": CRAWLER_UA},
    )

    assert response.status_code == 204

    events = _events(test_connection, profile["id"])

    assert len(events) == 1
    assert events[0].is_bot is True


def test_a_view_of_a_draft_or_unknown_page_records_nothing(
    client,
    anonymous_client,
    test_connection,
):
    _claim(client, "shahil")

    draft = anonymous_client.post("/api/v1/public/bio/shahil/page-view")
    missing = anonymous_client.post("/api/v1/public/bio/nobody_here/page-view")

    assert draft.status_code == 204
    assert missing.status_code == 204
    assert _events(test_connection) == []


# --- Block clicks ---------------------------------------------------------


def test_a_block_click_records_the_block(client, anonymous_client, test_connection):
    profile = _publish(client)

    block = _link(client, title="Tap me")

    response = anonymous_client.post(
        "/api/v1/public/bio/shahil/block-click",
        json={"block_id": block["id"]},
        headers={"User-Agent": IPHONE_UA},
    )

    assert response.status_code == 204, response.text

    events = _events(test_connection, profile["id"])

    assert len(events) == 1

    event = events[0]

    assert event.event_type == "block_click"
    assert event.block_id == block["id"]
    assert event.device_type == "mobile"
    assert event.os == "ios"
    assert event.is_bot is False


def test_a_click_for_another_page_block_records_nothing(
    client,
    client_factory,
    anonymous_client,
    test_connection,
):
    _publish(client, "shahil")

    other = client_factory(user_id="auth-user-2", email="other@links.test")

    _publish(other, "other_creator")

    foreign = _link(other, title="Not yours")

    response = anonymous_client.post(
        "/api/v1/public/bio/shahil/block-click",
        json={"block_id": foreign["id"]},
    )

    assert response.status_code == 204
    assert _events(test_connection) == []


def test_a_click_for_a_hidden_block_records_nothing(
    client,
    anonymous_client,
    test_connection,
):
    _publish(client)

    block = _link(client, title="Hidden")

    client.patch(f"/api/v1/bio/blocks/{block['id']}", json={"is_visible": False})

    response = anonymous_client.post(
        "/api/v1/public/bio/shahil/block-click",
        json={"block_id": block["id"]},
    )

    assert response.status_code == 204
    assert _events(test_connection) == []


def test_a_click_on_an_unknown_block_records_nothing(
    client,
    anonymous_client,
    test_connection,
):
    _publish(client)

    response = anonymous_client.post(
        "/api/v1/public/bio/shahil/block-click",
        json={"block_id": 999999},
    )

    assert response.status_code == 204
    assert _events(test_connection) == []


def test_bio_beacons_are_rate_limited(client, anonymous_client, monkeypatch):
    monkeypatch.setattr(
        "app.routes_public.BIO_EVENT_LIMITER",
        SlidingWindowLimiter(limit=2, window_seconds=60),
    )

    _publish(client)

    for _ in range(2):
        allowed = anonymous_client.post("/api/v1/public/bio/shahil/page-view")

        assert allowed.status_code == 204, allowed.text

    blocked = anonymous_client.post("/api/v1/public/bio/shahil/page-view")

    assert blocked.status_code == 429, blocked.text
    assert "retry-after" in blocked.headers


def test_a_block_click_needs_a_positive_block_id(client, anonymous_client):
    _publish(client)

    response = anonymous_client.post(
        "/api/v1/public/bio/shahil/block-click",
        json={"block_id": 0},
    )

    assert response.status_code == 422
