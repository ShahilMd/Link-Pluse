"""Database-independent AN-02d report mapping and route safety checks."""
from datetime import date
from unittest.mock import Mock
from uuid import UUID

import pytest
from fastapi import HTTPException
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import SQLAlchemyError

from app import bio_analytics, routes_bio
from app.analytics import report_range
from app.auth.tokens import AuthenticatedUser
from app.main import app

OWNER = UUID("00000000-0000-0000-0000-000000000001")
DATES = report_range(date(2026, 12, 1), date(2026, 12, 3))


def _db(rows):
    db = Mock()
    db.execute.return_value.all.return_value = rows
    return db


def test_report_maps_separate_metrics_with_unattributed_clicks():
    db = _db([
        ("profile", "creator", 0, 0, 1, None, None, None),
        ("daily", "2026-12-01", 2, 5, None, None, None, None),
        ("bots", None, 1, 2, None, None, None, None),
        ("block", None, 0, 0, 3, "link", "Idle", True),
        ("block", None, 0, 1, 2, "link", "Hidden", False),
        ("block", None, 0, 2, 1, "link", "Video", True),
        ("referrers", "instagram.com", 1, 0, None, None, None, None),
        ("referrers", None, 1, 0, None, None, None, None),
    ])
    result = bio_analytics.bio_report(db, OWNER, DATES, False)
    assert result.page_views == 2 and result.block_clicks == 5
    assert result.engagement_rate == 250.0
    assert result.known_bot_views == result.bot_views_excluded == 1
    assert result.known_bot_block_clicks == result.bot_block_clicks_excluded == 2
    assert [day.page_views for day in result.daily] == [2, 0, 0]
    assert [row.id for row in result.blocks] == [1, 2, 3]
    assert [row.id for row in result.top_blocks] == [1, 2]
    assert result.blocks[0].ctr == 100
    assert result.blocks[0].share_percent == 40
    assert result.unattributed_block_clicks == 2
    assert sum(row.views for row in result.referrers) == 2
    assert db.execute.call_count == 1
    query, params = db.execute.call_args.args
    assert params == {"owner_id": OWNER, "start": DATES[2], "end": DATES[3],
                      "include_bots": False, "block_limit": 50}
    assert set(query.compile(dialect=postgresql.dialect()).params) == set(params)


def test_empty_unclaimed_and_click_only_are_not_false_rates():
    empty = bio_analytics.bio_report(_db([]), OWNER, DATES, False)
    assert empty.profile_id is empty.username is None
    assert empty.engagement_rate is None
    assert empty.page_views == empty.block_clicks == 0
    assert len(empty.daily) == 3
    assert empty.top_blocks == []
    rows = [
        ("daily", "2026-12-01", 0, 2, None, None, None, None),
        ("block", None, 0, 2, 1, "link", "Video", True),
        ("bots", None, 0, 1, None, None, None, None),
    ]
    report = bio_analytics.bio_report(_db(rows), OWNER, DATES, True)
    assert report.engagement_rate is report.blocks[0].ctr is None
    assert report.blocks[0].share_percent == 100
    assert report.bot_block_clicks_excluded == 0
    assert report.known_bot_block_clicks == 1
    assert report.referrers == []


def test_top_n_other_and_tie_order():
    rows = [("daily", "2026-12-01", 26, 25, None, None, None, None)]
    rows.extend(("referrers", f"host-{i:02d}", 1, 0, None, None, None, None) for i in range(20))
    rows.append(("referrers", None, 1, 0, None, None, None, None))
    rows.extend(("block", None, 0, 1, i, "link", None, True) for i in reversed(range(1, 26)))
    report = bio_analytics.bio_report(_db(rows), OWNER, DATES, False)
    assert report.referrers[-1].is_other and report.referrers[-1].views == 5
    assert [row.id for row in report.top_blocks] == list(range(1, 21))


def test_route_applies_timeout_and_rolls_back(monkeypatch):
    db = Mock()
    user = AuthenticatedUser(id=str(OWNER), email="test@links.test", email_verified=True)

    def fail(session, owner, *args):
        assert session is db and owner == OWNER
        assert str(db.execute.call_args.args[0]) == "SET LOCAL statement_timeout = '5s'"
        raise SQLAlchemyError("private")

    monkeypatch.setattr(routes_bio, "bio_report", fail)
    with pytest.raises(HTTPException) as error:
        routes_bio.get_bio_analytics(db=db, current_user=user, from_date=None, to_date=None, include_bots=False)
    assert error.value.status_code == 503
    db.rollback.assert_called_once_with()


def test_openapi_has_bio_report():
    operation = app.openapi()["paths"]["/api/v1/bio/analytics"]["get"]
    assert operation["responses"]["200"]["content"]["application/json"]["schema"]["$ref"].endswith("/BioAnalyticsOut")
    assert {p["name"] for p in operation["parameters"]} == {"from", "to", "include_bots"}
