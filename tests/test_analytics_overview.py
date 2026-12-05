"""AN-02b: account-wide reports and dashboard overview (guarded Postgres)."""

from datetime import date, datetime, timedelta, timezone

import pytest
from sqlalchemy import insert, text

from app import analytics, routes
from app.models import BioPageEvent, ClickEvents, ShortLink


ALL_LINKS = "/api/v1/analytics/links"
OVERVIEW = "/api/v1/analytics/overview"
DATES = {"from": "2026-12-01", "to": "2026-12-03"}
START = datetime(2026, 11, 30, 18, 30, tzinfo=timezone.utc)


def _create(client, title="Same title"):
    response = client.post("/api/v1/links", json={
        "original_url": "https://example.com", "title": title,
    })
    assert response.status_code == 201, response.text
    return response.json()


def _event(connection, link, when=START, **fields):
    connection.execute(insert(ClickEvents).values(
        short_link_id=link["id"], clicked_at=when, **fields,
    ))


def _report(client, path=ALL_LINKS, **filters):
    response = client.get(path, params=filters)
    assert response.status_code == 200, response.text
    return response.json()


def test_all_links_scope_and_consistency(client_factory, test_connection):
    first = client_factory(user_id="first")
    other = client_factory(user_id="other", email="other@links.test")
    a, b, removed, empty = [_create(first) for _ in range(4)]
    theirs = _create(other)
    legacy_id = test_connection.scalar(insert(ShortLink).values(
        original_url="https://example.com", short_code="legacyxyz",
    ).returning(ShortLink.id))

    assert first.post(f"/api/v1/links/{b['id']}/deactivate").status_code == 200
    assert first.delete(f"/api/v1/links/{removed['id']}").status_code == 204

    _event(test_connection, a, START - timedelta(microseconds=1))
    _event(test_connection, a, deep_link_action="android_intent",
           referrer_host="instagram.com", source_app="instagram", device_type="mobile", country="IN")
    _event(test_connection, b, START + timedelta(days=2), deep_link_action="ios_interstitial")
    _event(test_connection, b, START + timedelta(days=3, microseconds=-1))
    _event(test_connection, a, is_bot=True, device_type="bot")
    _event(test_connection, a, deep_link_action="interstitial_tap")
    _event(test_connection, a, deep_link_action="web_fallback")
    _event(test_connection, a, START + timedelta(days=3))
    for link in (removed, theirs, {"id": legacy_id}):
        _event(test_connection, link)

    result = _report(first, **DATES)
    assert result["total_clicks"] == 3
    assert [row["clicks"] for row in result["daily"]] == [1, 0, 2]
    assert [row["app_routing_attempts"] for row in result["daily"]] == [1, 0, 1]
    assert result["bot_clicks_excluded"] == result["known_bot_clicks"] == 1
    assert result["deep_link"]["success_estimate"] == 50.0
    assert [(row["id"], row["clicks"]) for row in result["top_links"]] == [(b["id"], 2), (a["id"], 1)]
    assert result["top_links"][0]["short_code"] == b["short_code"]
    assert result["top_links"][0]["title"] == b["title"]
    for rows in (result["referrers"], result["source_apps"], result["countries"], *result["devices"].values()):
        assert sum(row["clicks"] for row in rows) == 3
        assert any(row["clicks"] > 0 for row in rows)

    # Compare to the existing per-link contracts with identical filters.
    individual = [_report(first, f"/api/v1/links/{link['id']}/analytics", **DATES) for link in (a, b, empty)]
    assert sum(report["total_clicks"] for report in individual) == result["total_clicks"]
    included = _report(first, **DATES, include_bots=True)
    assert included["total_clicks"] == 4
    assert included["bot_clicks_excluded"] == 0
    assert included["known_bot_clicks"] == 1
    assert included["deep_link"]["direct_web_redirects"] == 1
    assert [row["id"] for row in included["top_links"]] == [a["id"], b["id"]]
    assert _report(other, **DATES)["total_clicks"] == 1


def test_rankings_and_dimensions_are_bounded(client, test_connection):
    links = [_create(client) for _ in range(25)]
    for i, link in enumerate(links):
        _event(test_connection, link, referrer_host=f"host-{i:02d}.example")
    _event(test_connection, links[0])
    result = _report(client, **DATES)
    assert result["total_clicks"] == 26
    assert len(result["top_links"]) == 20
    assert [row["id"] for row in result["top_links"]] == [link["id"] for link in links[:20]]
    assert result["referrers"][-1] == {"host": "Other", "clicks": 5, "is_other": True}
    assert sum(row["clicks"] for row in result["referrers"]) == 26


def test_overview_windows_inventory_and_bio_views(client_factory, test_connection, monkeypatch):
    first = client_factory(user_id="first")
    other = client_factory(user_id="other", email="other@links.test")
    a, b, c, d, removed, idle = [_create(first) for _ in range(6)]
    theirs = _create(other)
    assert first.post(f"/api/v1/links/{b['id']}/deactivate").status_code == 200
    assert first.delete(f"/api/v1/links/{removed['id']}").status_code == 204
    dates = analytics.report_range(date(2026, 11, 4), date(2026, 12, 3))
    monkeypatch.setattr(analytics, "report_range", lambda *_: dates)
    today = dates[3] - timedelta(days=1)
    yesterday = today - timedelta(days=1)
    for link in (a, b, c, d):
        _event(test_connection, link, dates[2])
    _event(test_connection, a, today, deep_link_action="android_intent")
    _event(test_connection, b, yesterday)
    _event(test_connection, b, today - timedelta(microseconds=1), deep_link_action="ios_interstitial")
    _event(test_connection, b, today, deep_link_action="web_fallback")
    _event(test_connection, a, today, is_bot=True)
    _event(test_connection, a, dates[2] - timedelta(microseconds=1))
    _event(test_connection, a, dates[3])
    _event(test_connection, theirs, today)
    _event(test_connection, removed, today)

    def profile(client, username):
        res = client.put("/api/v1/bio/profile", json={"username": username})
        assert res.status_code == 201, res.text
        return res.json()["id"]

    own_profile = profile(first, "firstcreator")
    other_profile = profile(other, "othercreator")
    for pid, when, event_type, bot in [
        (own_profile, dates[2], "page_view", False),
        (own_profile, dates[3] - timedelta(microseconds=1), "page_view", False),
        (own_profile, today, "page_view", True),
        (own_profile, today, "block_click", False),
        (own_profile, dates[2] - timedelta(microseconds=1), "page_view", False),
        (own_profile, dates[3], "page_view", False),
        (other_profile, today, "page_view", False),
    ]:
        test_connection.execute(insert(BioPageEvent).values(
            bio_profile_id=pid, occurred_at=when, event_type=event_type, is_bot=bot,
        ))

    result = _report(first, OVERVIEW)
    assert result["range"] == {"from": "2026-11-04", "to": "2026-12-03", "timezone": "Asia/Kolkata"}
    assert result["total_links"] == 5
    assert result["active_links"] == 4
    assert result["disabled_links"] == 1
    assert result["total_clicks"] == 7
    assert result["today_clicks"] == 1
    assert result["yesterday_clicks"] == 2
    assert result["bio_page_views"] == 2
    assert result["bot_clicks_excluded"] == 1
    assert result["include_bots"] is False
    assert len(result["daily"]) == 7
    assert [row["clicks"] for row in result["daily"]] == [0, 0, 0, 0, 0, 2, 1]
    assert [row["id"] for row in result["top_links"]] == [b["id"], a["id"], c["id"]]
    assert result["deep_link"]["success_estimate"] == 50.0
    assert _report(first, **{"from": "2026-11-04", "to": "2026-12-03"})["total_clicks"] == 7


def test_empty_reports(client):
    result = _report(client)
    assert result["total_clicks"] == 0
    assert result["top_links"] == []
    assert len(result["daily"]) == 30
    assert all(row["clicks"] == row["app_routing_attempts"] == 0 for row in result["daily"])
    assert result["deep_link"]["success_estimate"] is None
    overview = _report(client, OVERVIEW)
    assert overview["total_links"] == overview["total_clicks"] == overview["bio_page_views"] == 0
    assert overview["today_clicks"] == overview["yesterday_clicks"] == 0
    assert len(overview["daily"]) == 7
    assert overview["top_links"] == []
    assert overview["deep_link"]["success_estimate"] is None


@pytest.mark.parametrize("filters", [
    {"from": "2026-12-01"},
    {"to": "2026-12-01"},
    {"from": "2026-12-02", "to": "2026-12-01"},
    {"from": "2026-01-01", "to": "2026-04-03"},
    {"include_bots": "maybe"},
])
def test_invalid_filters(client, filters):
    assert client.get(ALL_LINKS, params=filters).status_code == 422


@pytest.mark.parametrize("path", [ALL_LINKS, OVERVIEW])
def test_auth_required(anonymous_client, path):
    assert anonymous_client.get(path).status_code == 401


@pytest.mark.parametrize("path,service", [
    (ALL_LINKS, "all_links_report"), (OVERVIEW, "overview_report"),
])
def test_timeout_and_database_error(client, monkeypatch, path, service):
    original = getattr(routes, service)

    def failure(db, *args):
        assert db.scalar(text("SHOW statement_timeout")) == "5s"
        db.execute(text("SELECT 1 / 0"))

    monkeypatch.setattr(routes, service, failure)
    response = client.get(path)
    assert response.status_code == 503
    assert response.json()["detail"] == "Could not load analytics. Please retry."
    monkeypatch.setattr(routes, service, original)
    assert client.get(path).status_code == 200
