"""AN-02d integration coverage using the guarded migrated PostgreSQL DB."""
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import insert, text

from app import routes_bio
from app.models import BioPageEvent

BASE = "/api/v1/bio/analytics"
START = datetime(2026, 11, 30, 18, 30, tzinfo=timezone.utc)
DATES = {"from": "2026-12-01", "to": "2026-12-03"}


def _claim(client, username):
    res = client.put("/api/v1/bio/profile", json={"username": username})
    assert res.status_code == 201, res.text
    return res.json()["id"]


def _block(client, title="Link", **extra):
    res = client.post("/api/v1/bio/blocks", json={
        "type": "link", "title": title, "url": "https://example.com", **extra,
    })
    assert res.status_code == 201, res.text
    return res.json()["id"]


def _event(db, profile_id, when=START, event_type="page_view", **fields):
    db.execute(insert(BioPageEvent).values(
        bio_profile_id=profile_id, occurred_at=when, event_type=event_type, **fields,
    ))


def _report(client, **filters):
    res = client.get(BASE, params=filters)
    assert res.status_code == 200, res.text
    return res.json()


def test_bio_scoped_counts_and_retained_block_history(client_factory, test_connection):
    first = client_factory(user_id="bio-first")
    other = client_factory(user_id="bio-other", email="other@links.test")
    profile = _claim(first, "firstcreator")
    foreign = _claim(other, "othercreator")
    a, b, zero, removed = [_block(first, title) for title in ("A", "B", "Idle", "Removed")]
    foreign_block = _block(other)
    assert first.patch(f"/api/v1/bio/blocks/{b}", json={"is_visible": False}).status_code == 200
    _event(test_connection, profile, START - timedelta(microseconds=1))
    _event(test_connection, profile, referrer_host="instagram.com", source_app="instagram",
           device_type="mobile", os="ios", country="IN")
    _event(test_connection, profile, START + timedelta(days=2))
    _event(test_connection, profile, is_bot=True, device_type="bot")
    _event(test_connection, profile, START + timedelta(days=3))
    for block_id in (a, a, b, removed, foreign_block):
        _event(test_connection, profile, event_type="block_click", block_id=block_id)
    _event(test_connection, profile, event_type="block_click", block_id=a, is_bot=True)
    _event(test_connection, foreign)
    _event(test_connection, foreign, event_type="block_click", block_id=foreign_block)
    assert first.delete(f"/api/v1/bio/blocks/{removed}").status_code == 204

    report = _report(first, **DATES)
    assert report["profile_id"] == profile
    assert report["username"] == "firstcreator"
    assert report["page_views"] == 2
    assert report["block_clicks"] == 5
    assert report["engagement_rate"] == 250
    assert report["known_bot_views"] == report["bot_views_excluded"] == 1
    assert report["known_bot_block_clicks"] == report["bot_block_clicks_excluded"] == 1
    assert [row["page_views"] for row in report["daily"]] == [1, 0, 1]
    assert [row["block_clicks"] for row in report["daily"]] == [5, 0, 0]
    assert [(row["id"], row["clicks"]) for row in report["blocks"]] == [(a, 2), (b, 1), (zero, 0)]
    assert report["blocks"][0]["ctr"] == 100
    assert report["blocks"][0]["share_percent"] == 40
    assert report["blocks"][1]["is_visible"] is False
    assert report["unattributed_block_clicks"] == 2
    assert [row["id"] for row in report["top_blocks"]] == [a, b]
    for rows in (report["referrers"], report["source_apps"], report["countries"], *report["devices"].values()):
        assert sum(row["views"] for row in rows) == 2
    included = _report(first, **DATES, include_bots="true")
    assert included["page_views"] == 3 and included["block_clicks"] == 6
    assert included["bot_views_excluded"] == included["bot_block_clicks_excluded"] == 0
    assert _report(other, **DATES)["page_views"] == 1


def test_bounds_and_top_buckets(client, test_connection):
    profile = _claim(client, "bounded")
    blocks = [_block(client, f"Block {i}") for i in range(25)]
    for i, block in enumerate(blocks):
        _event(test_connection, profile, referrer_host=f"host-{i:02d}.example")
        _event(test_connection, profile, event_type="block_click", block_id=block)
    _event(test_connection, profile)
    report = _report(client, **{"from": "2026-01-01", "to": "2026-04-02"})
    assert len(report["daily"]) == 92
    assert report["page_views"] == 0
    report = _report(client, **DATES)
    assert len(report["top_blocks"]) == 20
    assert [row["id"] for row in report["top_blocks"]] == blocks[:20]
    assert len(report["blocks"]) == 25
    assert report["referrers"][-1] == {"host": "Other", "views": 5, "is_other": True}
    assert sum(row["views"] for row in report["referrers"]) == 26


def test_unclaimed_and_click_only_profile(client, test_connection):
    report = _report(client)
    assert report["profile_id"] is report["username"] is None
    assert report["page_views"] == report["block_clicks"] == 0
    assert report["engagement_rate"] is None
    assert len(report["daily"]) == 30
    assert report["blocks"] == []
    profile = _claim(client, "clickonly")
    block = _block(client)
    _event(test_connection, profile, event_type="block_click", block_id=block)
    report = _report(client, **DATES)
    assert report["page_views"] == 0 and report["block_clicks"] == 1
    assert report["engagement_rate"] is None and report["blocks"][0]["ctr"] is None
    assert report["referrers"] == []


@pytest.mark.parametrize("filters", [
    {"from": "2026-12-01"}, {"to": "2026-12-01"},
    {"from": "2026-12-02", "to": "2026-12-01"},
    {"from": "2026-01-01", "to": "2026-04-03"}, {"include_bots": "maybe"},
])
def test_invalid_filters(client, filters):
    assert client.get(BASE, params=filters).status_code == 422


def test_auth_required(anonymous_client):
    assert anonymous_client.get(BASE).status_code == 401


def test_timeout_and_database_error(client, monkeypatch):
    original = routes_bio.bio_report

    def fail(db, *args):
        assert db.scalar(text("SHOW statement_timeout")) == "5s"
        db.execute(text("SELECT 1 / 0"))

    monkeypatch.setattr(routes_bio, "bio_report", fail)
    assert client.get(BASE).status_code == 503
    monkeypatch.setattr(routes_bio, "bio_report", original)
    assert client.get(BASE).status_code == 200
