"""AN-02c database-independent query mapping and route checks."""

from collections import namedtuple
from datetime import date
from unittest.mock import Mock
from uuid import UUID

import pytest
from fastapi import HTTPException
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import SQLAlchemyError

from app import analytics, routes_campaigns
from app.auth.tokens import AuthenticatedUser
from app.main import app

OWNER = UUID("00000000-0000-0000-0000-000000000001")
DATES = analytics.report_range(date(2026, 12, 1), date(2026, 12, 3))
Row = namedtuple("Row", "kind label clicks attempts link_id short_code title",
                 defaults=(None, None, None))


def _db(rows):
    db = Mock()
    db.execute.return_value.all.return_value = rows
    return db


def test_campaign_report_maps_snapshot_and_page():
    db = _db([
        Row("campaign", None, 0, 0, 7, None, "Launch"),
        Row("link_count", None, 3, 0),
        Row("daily", "2026-12-01", 5, 2),
        Row("action", "android_intent", 2, 0),
        Row("action", "web_fallback", 1, 0),
        Row("top_link", None, 5, 0, 8, "abc", "Title"),
        Row("member", "7", 0, 0, 9, "def", None),
        Row("member", "7", 5, 0, 8, "abc", "Title"),
        Row("member", "7", 0, 0, 10, "ghi", None),
    ])
    result = analytics.campaign_report(db, OWNER, 7, DATES, False, 0, 2)
    assert result.campaign_name == "Launch"
    assert result.total_links == 3
    assert result.total_clicks == 5
    assert result.deep_link.success_estimate == 50.0
    assert [row.id for row in result.links] == [8, 9]
    assert result.links[1].clicks == 0
    assert result.next_after_id == 9
    assert result.top_links[0].id == 8
    assert db.execute.call_count == 1
    query, params = db.execute.call_args.args
    assert params == {"owner_id": OWNER, "campaign_id": 7, "start": DATES[2],
                      "end": DATES[3], "include_bots": False, "rank_limit": 20,
                      "after_id": 0, "page_size": 3}
    assert set(query.compile(dialect=postgresql.dialect()).params) == set(params)
    assert "e.campaign_id" not in str(query)
    assert "l.owner_id = :owner_id" in str(query)
    assert "l.campaign_id" in str(query)


def test_all_campaigns_empty_is_not_a_404():
    db = _db([Row("link_count", None, 0, 0)])
    result = analytics.campaign_report(db, OWNER, None, DATES, True, 0, 25)
    assert result.campaign_id is result.campaign_name is None
    assert result.total_clicks == result.total_links == 0
    assert result.next_after_id is None
    assert len(result.daily) == 3
    assert result.links == []
    assert result.include_bots is True


def test_missing_campaign_is_non_disclosing():
    db = _db([Row("link_count", None, 0, 0)])
    with pytest.raises(HTTPException) as exc:
        analytics.campaign_report(db, OWNER, 7, DATES, False, 0, 25)
    assert exc.value.status_code == 404
    assert exc.value.detail == "Campaign not found."


@pytest.mark.parametrize("campaign_id", [None, 7])
def test_report_route_timeout_and_rollback(monkeypatch, campaign_id):
    db = Mock()
    user = AuthenticatedUser(id=str(OWNER), email="test@links.test", email_verified=True)

    def fail(session, owner, selected, *args):
        assert session is db
        assert owner == OWNER
        assert selected == campaign_id
        assert str(db.execute.call_args.args[0]) == "SET LOCAL statement_timeout = '5s'"
        raise SQLAlchemyError("internal error")

    monkeypatch.setattr(routes_campaigns, "campaign_report", fail)
    with pytest.raises(HTTPException) as exc:
        routes_campaigns._campaign_report(db, user, campaign_id, None, None, False, 0, 25)
    assert exc.value.status_code == 503
    db.rollback.assert_called_once_with()


def test_routes_openapi_contract():
    paths = app.openapi()["paths"]
    for route in ("/api/v1/campaigns/report", "/api/v1/campaigns/{campaign_id}/report"):
        operation = paths[route]["get"]
        assert operation["responses"]["200"]["content"]["application/json"]["schema"]["$ref"].endswith("/CampaignAnalyticsOut")
        assert {p["name"] for p in operation["parameters"] if p["in"] == "query"} == {
            "from", "to", "include_bots", "after_id", "limit",
        }
