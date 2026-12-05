"""AN-02a: bounded per-link analytics over the migrated PostgreSQL schema."""

from datetime import date, datetime, timedelta, timezone

import pytest
from sqlalchemy import insert, text

from app.models import ClickEvents


def _create(client):
    response = client.post("/api/v1/links", json={"original_url": "https://example.com"})
    assert response.status_code == 201, response.text
    return response.json()["id"]


def _event(connection, link_id, when, **fields):
    connection.execute(insert(ClickEvents).values(
        short_link_id=link_id, clicked_at=when, **fields,
    ))


def _report(client, link_id, **filters):
    response = client.get(f"/api/v1/links/{link_id}/analytics", params=filters)
    assert response.status_code == 200, response.text
    return response.json()


def test_report_midnight_filters_and_bucket_consistency(client, test_connection):
    link_id = _create(client)
    other_link = _create(client)
    # Dec 1, 00:00 IST = Nov 30, 18:30 UTC.
    start = datetime(2026, 11, 30, 18, 30, tzinfo=timezone.utc)
    end = start + timedelta(days=3)
    _event(test_connection, link_id, start - timedelta(microseconds=1))
    _event(test_connection, link_id, start, referrer_host="instagram.com",
           source_app="instagram", device_type="mobile", os="android", browser="webview",
           country="IN", deep_link_action="android_intent")
    _event(test_connection, link_id, start + timedelta(days=2), deep_link_action="ios_interstitial")
    _event(test_connection, link_id, end - timedelta(microseconds=1), deep_link_action="none")
    _event(test_connection, link_id, start, is_bot=True, device_type="bot")
    _event(test_connection, link_id, start, deep_link_action="interstitial_tap")
    _event(test_connection, link_id, start, deep_link_action="web_fallback")
    _event(test_connection, link_id, end)
    _event(test_connection, other_link, start)
    dates = {"from": "2026-12-01", "to": "2026-12-03"}
    result = _report(client, link_id, **dates)
    assert result["range"] == {**dates, "timezone": "Asia/Kolkata"}
    assert [row["clicks"] for row in result["daily"]] == [1, 0, 2]
    assert [row["app_routing_attempts"] for row in result["daily"]] == [1, 0, 1]
    assert result["total_clicks"] == 3
    assert result["known_bot_clicks"] == result["bot_clicks_excluded"] == 1
    assert result["deep_link"] == {
        "eligible": 2, "android_intent": 1, "ios_interstitial": 1,
        "interstitial_tap": 1, "web_fallback": 1, "direct_web_redirects": 1,
        "success_estimate": 50.0,
    }
    assert any(row["host"] is None for row in result["referrers"])
    for rows in [result["referrers"], result["source_apps"], result["countries"],
                 *result["devices"].values()]:
        assert sum(row["clicks"] for row in rows) == result["total_clicks"]

    included = _report(client, link_id, **dates, include_bots="true")
    assert included["total_clicks"] == 4
    assert included["known_bot_clicks"] == 1
    assert included["bot_clicks_excluded"] == 0
    assert included["deep_link"]["direct_web_redirects"] == 1
    assert sum(row["clicks"] for row in included["daily"]) == 4
    for rows in [included["referrers"], included["source_apps"], included["countries"],
                 *included["devices"].values()]:
        assert sum(row["clicks"] for row in rows) == 4


def test_top_20_and_other_preserve_unknown_and_total(client, test_connection):
    link_id = _create(client)
    when = datetime(2026, 12, 1, tzinfo=timezone.utc)
    for index in range(25):
        _event(test_connection, link_id, when, referrer_host=f"host-{index:02d}.example")
    _event(test_connection, link_id, when)
    result = _report(client, link_id, **{"from": "2026-12-01", "to": "2026-12-01"})
    assert len(result["referrers"]) == 22
    assert result["referrers"][-1] == {"host": "Other", "clicks": 5, "is_other": True}
    assert any(row["host"] is None and row["clicks"] == 1 for row in result["referrers"])
    assert sum(row["clicks"] for row in result["referrers"]) == 26


def test_empty_report_has_30_zero_filled_days(client):
    result = _report(client, _create(client))
    assert len(result["daily"]) == 30
    assert all(point["clicks"] == point["app_routing_attempts"] == 0 for point in result["daily"])
    assert date.fromisoformat(result["range"]["to"]) - date.fromisoformat(result["range"]["from"]) == timedelta(days=29)
    assert result["deep_link"]["success_estimate"] is None


@pytest.mark.parametrize("filters", [
    {"from": "2026-12-01"},
    {"to": "2026-12-01"},
    {"from": "2026-12-02", "to": "2026-12-01"},
    {"from": "2026-01-01", "to": "2026-04-03"},
    {"from": "not-a-date", "to": "2026-12-01"},
    {"from": "9999-12-31", "to": "9999-12-31"},
])
def test_invalid_ranges(client, filters):
    response = client.get(f"/api/v1/links/{_create(client)}/analytics", params=filters)
    assert response.status_code == 422, response.text


def test_inclusive_range_limit_and_timeout(client, monkeypatch):
    from app import routes

    link_id = _create(client)
    original = routes.link_report

    def check_timeout(db, *args):
        assert db.scalar(text("SHOW statement_timeout")) == "5s"
        return original(db, *args)

    monkeypatch.setattr(routes, "link_report", check_timeout)
    result = _report(client, link_id, **{"from": "2026-01-01", "to": "2026-04-02"})
    assert len(result["daily"]) == 92


def test_missing_link_report(client):
    response = client.get("/api/v1/links/999999999/analytics")
    assert response.status_code == 404, response.text
