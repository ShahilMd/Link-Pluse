"""AN-02c: current campaign membership, scoped aggregate and member pages."""

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import insert, text, update

from app import routes_campaigns
from app.models import ClickEvents, ShortLink


BASE = "/api/v1/campaigns"
DATES = {"from": "2026-12-01", "to": "2026-12-03"}
START = datetime(2026, 11, 30, 18, 30, tzinfo=timezone.utc)


def _campaign(client, name):
    response = client.post(BASE, json={"name": name})
    assert response.status_code == 201, response.text
    return response.json()


def _link(client, campaign_id=None):
    response = client.post("/api/v1/links", json={
        "original_url": "https://example.com", "campaign_id": campaign_id,
        "title": "Same title",
    })
    assert response.status_code == 201, response.text
    return response.json()


def _event(connection, link, when=START, **fields):
    connection.execute(insert(ClickEvents).values(
        short_link_id=link["id"], clicked_at=when, **fields,
    ))


def _report(client, campaign=None, **filters):
    path = f"{BASE}/{campaign['id']}/report" if campaign else f"{BASE}/report"
    response = client.get(path, params=filters)
    assert response.status_code == 200, response.text
    return response.json()


def test_membership_moves_history_and_all_campaigns_exclude_ungrouped(client, test_connection):
    a = _campaign(client, "Launch")
    b = _campaign(client, "Community")
    moved = _link(client, a["id"])
    disabled = _link(client, b["id"])
    idle = _link(client, b["id"])
    removed = _link(client, b["id"])
    ungrouped = _link(client)
    _event(test_connection, moved, START, campaign_id=a["id"], deep_link_action="android_intent",
           referrer_host="instagram.com", source_app="instagram")
    _event(test_connection, moved, START - timedelta(microseconds=1), campaign_id=a["id"])
    _event(test_connection, moved, START + timedelta(days=3), campaign_id=a["id"])
    _event(test_connection, moved, START, campaign_id=a["id"], is_bot=True)
    _event(test_connection, moved, START, campaign_id=a["id"], deep_link_action="web_fallback")
    _event(test_connection, disabled, START + timedelta(days=2), deep_link_action="ios_interstitial")
    _event(test_connection, disabled, START + timedelta(days=3, microseconds=-1))
    _event(test_connection, removed)
    _event(test_connection, ungrouped, campaign_id=b["id"])
    assert client.patch(f"/api/v1/links/{moved['id']}", json={"campaign_id": b["id"]}).status_code == 200
    assert client.post(f"/api/v1/links/{disabled['id']}/deactivate").status_code == 200
    assert client.delete(f"/api/v1/links/{removed['id']}").status_code == 204

    old = _report(client, a, **DATES)
    assert old["total_clicks"] == old["total_links"] == 0
    result = _report(client, b, **DATES)
    assert result["campaign_id"] == b["id"]
    assert result["campaign_name"] == b["name"]
    assert result["total_links"] == 3
    assert result["total_clicks"] == 3
    assert [row["clicks"] for row in result["daily"]] == [1, 0, 2]
    assert result["known_bot_clicks"] == result["bot_clicks_excluded"] == 1
    assert result["deep_link"]["success_estimate"] == 50.0
    assert result["deep_link"]["direct_web_redirects"] == 1
    assert [(row["id"], row["clicks"]) for row in result["links"]] == [
        (moved["id"], 1), (disabled["id"], 2), (idle["id"], 0),
    ]
    assert all(row["campaign_id"] == b["id"] for row in result["links"])
    assert [row["id"] for row in result["top_links"]] == [disabled["id"], moved["id"]]
    assert "current campaign membership" in result["definitions"]["campaign_membership"]
    for rows in (result["referrers"], result["source_apps"], result["countries"], *result["devices"].values()):
        assert sum(row["clicks"] for row in rows) == result["total_clicks"]
    included = _report(client, b, **DATES, include_bots=True)
    assert included["total_clicks"] == 4
    assert included["bot_clicks_excluded"] == 0
    assert sum(row["clicks"] for row in included["links"]) == 4

    # All campaigns sums the selected campaign reports, not all smart links.
    all_groups = _report(client, **DATES)
    assert all_groups["campaign_id"] is None
    assert all_groups["total_clicks"] == result["total_clicks"]
    assert all_groups["links"] == result["links"]
    assert client.patch(f"{BASE}/{b['id']}", json={"name": "Renamed"}).status_code == 200
    assert _report(client, b, **DATES)["campaign_name"] == "Renamed"
    assert client.delete(f"{BASE}/{b['id']}").status_code == 204
    assert client.get(f"{BASE}/{b['id']}/report").status_code == 404
    assert _report(client, **DATES)["total_clicks"] == 0


def test_all_campaigns_combines_groups_once(client, test_connection):
    first = _campaign(client, "First")
    second = _campaign(client, "Second")
    a = _link(client, first["id"])
    b = _link(client, second["id"])
    _event(test_connection, a)
    _event(test_connection, b, START + timedelta(days=1))
    _event(test_connection, b, START + timedelta(days=1))
    totals = _report(client, **DATES)
    assert totals["total_links"] == 2
    assert totals["total_clicks"] == 3
    assert [row["clicks"] for row in totals["daily"]] == [1, 2, 0]
    assert totals["total_clicks"] == sum(
        _report(client, group, **DATES)["total_clicks"] for group in (first, second)
    )
    assert {row["campaign_id"] for row in totals["links"]} == {first["id"], second["id"]}
    assert client.patch(f"/api/v1/links/{a['id']}", json={"campaign_id": None}).status_code == 200
    assert _report(client, **DATES)["total_clicks"] == 2


def test_report_scope_is_private_even_with_inconsistent_membership(client_factory, test_connection):
    first = client_factory(user_id="campaign-first")
    second = client_factory(user_id="campaign-second", email="second@links.test")
    ours = _campaign(first, "Our campaign")
    theirs = _campaign(second, "Their campaign")
    mine = _link(first, ours["id"])
    other = _link(second, theirs["id"])
    _event(test_connection, mine)
    _event(test_connection, other)
    # The DB FK alone allows this inconsistent row. The report must check
    # BOTH link owner and current campaign owner, not trust the FK alone.
    test_connection.execute(insert(ShortLink).values(
        short_code="legacycamp", original_url="https://example.com", campaign_id=ours["id"],
    ))
    test_connection.execute(update(ShortLink).where(
        ShortLink.id == other["id"],
    ).values(campaign_id=ours["id"]))

    missing = first.get(f"{BASE}/999999999/report")
    foreign = first.get(f"{BASE}/{theirs['id']}/report")
    assert missing.status_code == foreign.status_code == 404
    assert missing.json() == foreign.json()
    result = _report(first, **DATES)
    assert result["total_links"] == result["total_clicks"] == 1
    assert [row["id"] for row in result["links"]] == [mine["id"]]
    assert _report(second, **DATES)["total_links"] == 0


def test_pagination_is_bounded_and_does_not_change_totals(client, test_connection):
    campaign = _campaign(client, "Big group")
    links = [_link(client, campaign["id"]) for _ in range(22)]
    for index, link in enumerate(links):
        _event(test_connection, link, referrer_host=f"host-{index:02}.example")
    _event(test_connection, links[-1])
    first = _report(client, campaign, **DATES, limit=10)
    second = _report(client, campaign, **DATES, limit=10, after_id=first["next_after_id"])
    third = _report(client, campaign, **DATES, limit=10, after_id=second["next_after_id"])
    assert [len(page["links"]) for page in (first, second, third)] == [10, 10, 2]
    assert third["next_after_id"] is None
    assert [row["id"] for page in (first, second, third) for row in page["links"]] == [
        link["id"] for link in links
    ]
    for page in (first, second, third):
        assert page["total_links"] == 22
        assert page["total_clicks"] == 23
        assert len(page["top_links"]) == 20
        assert page["top_links"][0]["id"] == links[-1]["id"]
        assert page["referrers"][-1] == {"host": "Other", "clicks": 2, "is_other": True}


def test_empty_campaign_and_all_campaigns(client):
    campaign = _campaign(client, "Empty")
    for result in [_report(client, campaign), _report(client)]:
        assert result["total_clicks"] == result["total_links"] == 0
        assert result["links"] == result["top_links"] == []
        assert result["next_after_id"] is None
        assert len(result["daily"]) == 30
        assert all(row["clicks"] == 0 for row in result["daily"])
        assert result["deep_link"]["success_estimate"] is None


@pytest.mark.parametrize("filters", [
    {"from": "2026-12-01"}, {"from": "2026-01-01", "to": "2026-04-03"},
    {"include_bots": "maybe"}, {"limit": 0}, {"limit": 101}, {"after_id": -1},
])
def test_invalid_filters(client, filters):
    assert client.get(f"{BASE}/report", params=filters).status_code == 422


@pytest.mark.parametrize("path", [f"{BASE}/report", f"{BASE}/1/report"])
def test_auth_required(anonymous_client, path):
    assert anonymous_client.get(path).status_code == 401


def test_database_failure_rolls_back(client, monkeypatch):
    original = routes_campaigns.campaign_report

    def fail(db, *args):
        assert db.scalar(text("SHOW statement_timeout")) == "5s"
        db.execute(text("SELECT 1 / 0"))

    monkeypatch.setattr(routes_campaigns, "campaign_report", fail)
    response = client.get(f"{BASE}/report")
    assert response.status_code == 503
    assert response.json()["detail"] == "Could not load analytics. Please retry."
    monkeypatch.setattr(routes_campaigns, "campaign_report", original)
    assert client.get(f"{BASE}/report").status_code == 200


@pytest.mark.parametrize("include_bots", [False, True])
def test_campaign_csv_matches_report_and_escapes_formula_fields(
    client, test_connection, include_bots,
):
    import csv
    from io import StringIO

    campaign = _campaign(client, "=Launch")
    link = _link(client, campaign["id"])
    idle = _link(client, campaign["id"])
    test_connection.execute(update(ShortLink).where(ShortLink.id == link["id"]).values(title="@Offer"))
    _event(test_connection, link, referrer_host="example.net", source_app="instagram",
           deep_link_action="android_intent")
    _event(test_connection, link, referrer_host="example.net", source_app="instagram", is_bot=True)
    _event(test_connection, link, deep_link_action="web_fallback")
    filters = {**DATES, "include_bots": include_bots}
    report = _report(client, campaign, **filters)
    response = client.get(f"{BASE}/{campaign['id']}/report.csv", params=filters)
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("text/csv")
    assert response.headers["cache-control"] == "no-store"
    rows = list(csv.reader(StringIO(response.text)))
    start = next(i for i, row in enumerate(rows) if row[:2] == ["date", "link/page"])
    daily = rows[start + 1:start + 4]
    assert [int(row[2]) for row in daily] == [day["clicks"] for day in report["daily"]]
    assert daily[0][1:] == ["'=Launch", str(report["total_clicks"]), "1", "instagram", "0.0"]
    assert daily[1][2:] == ["0", "0", "", ""]
    assert [int(row[0]) for row in rows[-2:]] == [link["id"], idle["id"]]
    assert rows[-2][2] == "'@Offer"
    assert rows[-1][-1] == "0"


def test_campaign_csv_is_private(client_factory):
    owner = client_factory(user_id="csv-owner", email="owner@links.test")
    other = client_factory(user_id="csv-other", email="other@links.test")
    campaign = _campaign(owner, "Owned CSV")
    assert other.get(f"{BASE}/{campaign['id']}/report.csv").status_code == 404
    own_csv = owner.get(f"{BASE}/report.csv")
    assert own_csv.status_code == 200
    assert "All campaigns" in own_csv.text
