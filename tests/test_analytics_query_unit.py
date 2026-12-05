"""Database-independent checks; the PostgreSQL fixture suite remains the gate."""

from collections import namedtuple
from datetime import date, datetime, timezone
from unittest.mock import Mock
from uuid import UUID

import pytest
from fastapi import HTTPException
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import SQLAlchemyError

from app import analytics, routes
from app.auth.tokens import AuthenticatedUser
from app.main import app
from app.models import ShortLink


OWNER = UUID("00000000-0000-0000-0000-000000000001")
DATES = analytics.report_range(date(2026, 12, 1), date(2026, 12, 3))
Row = namedtuple("Row", "kind label clicks attempts link_id short_code title",
                 defaults=(None, None, None))


def _db(rows):
    db = Mock()
    db.execute.return_value.all.return_value = rows
    return db


def test_all_links_response_mapping():
    rows = [
        Row("daily", "2026-12-01", 5, 2),
        Row("action", "android_intent", 2, 0),
        Row("action", "web_fallback", 1, 0),
        Row("bots", None, 1, 0),
        Row("web", None, 3, 0),
        Row("referrers", None, 1, 0),
        Row("referrers", "example.com", 3, 0),
        Row("top_link", None, 1, 0, 3, "ccc", "Same"),
        Row("top_link", None, 2, 0, 2, "bbb", "Same"),
        Row("top_link", None, 2, 0, 1, "aaa", None),
    ]
    db = _db(rows)
    result = analytics.all_links_report(db, OWNER, DATES, False)
    assert db.execute.call_count == 1
    query, params = db.execute.call_args.args
    assert params == {"owner_id": OWNER, "start": DATES[2], "end": DATES[3],
                      "include_bots": False, "rank_limit": 20}
    assert set(query.compile(dialect=postgresql.dialect()).params) == set(params)
    assert result.total_clicks == 5
    assert [row.clicks for row in result.daily] == [5, 0, 0]
    assert result.bot_clicks_excluded == 1
    assert result.deep_link.success_estimate == 50.0
    assert [row.id for row in result.top_links] == [1, 2, 3]
    assert result.referrers[-1].is_other
    assert result.referrers[-1].clicks == 1
    assert result.model_dump(by_alias=True)["range"]["from"] == DATES[0]


def test_per_link_metadata_remains_compatible():
    db = _db([Row("daily", "2026-12-01", 1, 0)])
    link = ShortLink(id=7, short_code="legacy", original_url="https://example.com",
                     created_at=datetime(2026, 11, 30, tzinfo=timezone.utc))
    report = analytics.link_report(db, link, DATES, False)
    assert report.short_code == link.short_code
    assert report.original_url == link.original_url
    assert report.created_at == link.created_at
    assert report.total_clicks == 1
    assert report.model_dump(by_alias=True)["range"]["to"] == DATES[1]


def test_overview_response_mapping(monkeypatch):
    dates = analytics.report_range(date(2026, 11, 4), date(2026, 12, 3))
    monkeypatch.setattr(analytics, "report_range", lambda *_: dates)
    db = _db([
        Row("daily", "2026-11-04", 10, 0),
        Row("daily", "2026-12-02", 2, 0),
        Row("daily", "2026-12-03", 1, 1),
        Row("action", "android_intent", 1, 0),
        Row("bots", None, 1, 0),
        Row("inventory", "active", 4, 0),
        Row("inventory", "disabled", 3, 0),
        Row("bio_views", None, 8, 0),
        Row("top_link", None, 13, 0, 1, "aaa", "Example"),
    ])
    report = analytics.overview_report(db, OWNER)
    assert report.total_links == 7
    assert report.total_clicks == 13
    assert report.today_clicks == 1
    assert report.yesterday_clicks == 2
    assert report.bio_page_views == 8
    assert [row.clicks for row in report.daily] == [0, 0, 0, 0, 0, 2, 1]
    assert report.deep_link.success_estimate == 100.0
    assert db.execute.call_count == 1
    assert db.execute.call_args.args[1]["rank_limit"] == 3
    assert db.execute.call_args.args[1]["include_bots"] is False
    assert set(db.execute.call_args.args[0].compile(dialect=postgresql.dialect()).params) == {
        "owner_id", "start", "end", "include_bots", "rank_limit",
    }


@pytest.mark.parametrize("endpoint,service,kwargs", [
    (routes.get_all_links_analytics, "all_links_report",
     {"from_date": None, "to_date": None, "include_bots": False}),
    (routes.get_analytics_overview, "overview_report", {}),
])
def test_routes_apply_timeout_and_rollback(endpoint, service, kwargs, monkeypatch):
    db = Mock()
    user = AuthenticatedUser(id=str(OWNER), email="creator@links.test", email_verified=True)

    def fail(session, owner_id, *args):
        assert session is db
        assert owner_id == OWNER
        assert str(db.execute.call_args.args[0]) == "SET LOCAL statement_timeout = '5s'"
        raise SQLAlchemyError("internal database failure")

    monkeypatch.setattr(routes, service, fail)
    with pytest.raises(HTTPException) as error:
        endpoint(db=db, current_user=user, **kwargs)
    db.rollback.assert_called_once_with()
    assert error.value.status_code == 503
    assert error.value.detail == "Could not load analytics. Please retry."


def test_routes_and_response_models_are_in_openapi():
    paths = app.openapi()["paths"]
    for path, name in (
        ("/api/v1/analytics/links", "AllLinksAnalyticsOut"),
        ("/api/v1/analytics/overview", "OverviewAnalyticsOut"),
    ):
        schema = paths[path]["get"]["responses"]["200"]["content"]["application/json"]["schema"]
        assert schema["$ref"].endswith("/" + name)
    assert {param["name"] for param in paths["/api/v1/analytics/links"]["get"]["parameters"]} == {
        "from", "to", "include_bots",
    }


@pytest.mark.parametrize("start,end", [
    (date(2026, 12, 1), None),
    (None, date(2026, 12, 1)),
    (date(2026, 12, 2), date(2026, 12, 1)),
    (date(2026, 1, 1), date(2026, 4, 3)),
])
def test_range_validation(start, end):
    with pytest.raises(HTTPException) as error:
        analytics.report_range(start, end)
    assert error.value.status_code == 422


def test_utc_range_boundaries():
    assert DATES[2] == datetime(2026, 11, 30, 18, 30, tzinfo=timezone.utc)
    assert DATES[3] == datetime(2026, 12, 3, 18, 30, tzinfo=timezone.utc)
