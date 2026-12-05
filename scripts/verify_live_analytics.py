"""Read-only smoke verification of AN-02b/c/d against the configured DATABASE_URL.

Run from the repository root: uv run python -m scripts.verify_live_analytics
This is NOT the destructive pytest fixture suite. No credentials, account IDs,
titles or URLs are printed. The actual SQL runs in a read-only snapshot.
Authentication is deliberately not exercised: the script calls private route
functions internally using an existing owner ID, without syncing auth users.
"""

import logging
import re
from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.analytics import report_range
from app.auth.tokens import AuthenticatedUser
from app.database import engine
from app.models import BioPageEvent, BioProfile, Campaign, ClickEvents, ShortLink
from app.routes import get_all_links_analytics, get_analytics_overview
from app.routes_bio import get_bio_analytics
from app.routes_campaigns import get_all_campaigns_report, get_campaign_report
from app.schemas import AllLinksAnalyticsOut, CampaignAnalyticsOut


# Check the schema before issuing any report SQL. These are fixed resource
# names, not information read from user data or the authentication schema.
_REQUIRED_COLUMNS = {
    "campaigns": {"id", "owner_id", "name"},
    "short_links": {"id", "owner_id", "campaign_id", "short_code", "title", "status"},
    "click_events": {column.name for column in ClickEvents.__table__.columns},
    "bio_profiles": {"id", "owner_id"},
    "bio_blocks": {"id", "profile_id", "type", "title", "is_visible"},
    "bio_page_events": {"id", "bio_profile_id", "occurred_at", "event_type", "is_bot",
                        "block_id", "referrer_host", "source_app", "device_type", "os", "country"},
}
_EXPECTED_REVISION = "20261204_06"

_SQLSTATE_HINTS = {
    "42P01": "Undefined table: check the resource Alembic migration.",
    "42703": "Undefined column: check the resource Alembic migration.",
    "42501": "Insufficient PostgreSQL privileges.",
    "42601": "SQL syntax error.",
    "42804": "SQL type mismatch.",
    "42883": "SQL function or operator does not exist for these argument types.",
    "42P18": "PostgreSQL could not infer a parameter type.",
    "25001": "Transaction state does not allow the requested transaction setting.",
    "25006": "Write rejected by the read-only transaction.",
    "57014": "Query cancelled or statement timeout exceeded.",
    "26000": "Prepared statement unavailable (check connection pooler mode).",
    "42P05": "Duplicate prepared statement (check connection pooler mode).",
}


def _preflight_schema(db: Session) -> bool:
    """Read only the metadata needed by these reports, not row data."""
    print(f"CHECK: resource schema (expected Alembic revision {_EXPECTED_REVISION})")
    if db.scalar(text("SELECT to_regclass('alembic_version') IS NOT NULL")):
        revisions = list(db.scalars(text("SELECT version_num FROM alembic_version")))
        # Only print normal revision IDs, never arbitrary database values.
        safe_revisions = [rev for rev in revisions if re.fullmatch(r"[0-9]{8}_[0-9]{2}", rev)]
        print("Database revision:", ", ".join(safe_revisions) or "unknown")
        if revisions != [_EXPECTED_REVISION]:
            print("NOTE: revision does not match this checkout; review migration status.")
    else:
        print("NOTE: alembic_version table is missing from the current search path.")

    missing = []
    for table, required in _REQUIRED_COLUMNS.items():
        columns = set(db.scalars(text("""
            SELECT attname FROM pg_catalog.pg_attribute
            WHERE attrelid = to_regclass(:table_name)
              AND attnum > 0 AND NOT attisdropped
        """), {"table_name": table}))
        if not columns:
            missing.append(f"missing table: {table}")
        else:
            missing.extend(f"missing column: {table}.{column}"
                           for column in sorted(required - columns))
    if missing:
        for item in missing:
            print("SCHEMA:", item)
        print("FAIL: resource schema is incomplete; review Alembic revision before retrying.")
        return False
    print("PASS: required resource tables and columns exist")
    return True


def _safe_error_details(error: Exception) -> list[str]:
    """Find the underlying SQLSTATE even when a route mapped it to HTTP 503.

    No raw exception message, SQL parameters, connection string or record
    values are printed. psycopg's SQLSTATE is a fixed-format protocol code.
    """
    details = [f"BLOCKED/FAILED: live analytics check: {type(error).__name__}"]
    if isinstance(error, HTTPException):
        details.append(f"HTTP status: {error.status_code}")
    pending = [error]
    seen = set()
    while pending:
        current = pending.pop()
        if id(current) in seen:
            continue
        seen.add(id(current))
        sqlstate = getattr(current, "sqlstate", None)
        if isinstance(sqlstate, str) and re.fullmatch(r"[0-9A-Z]{5}", sqlstate):
            details.append(f"PostgreSQL SQLSTATE: {sqlstate}")
            hint = _SQLSTATE_HINTS.get(sqlstate)
            if hint:
                details.append(hint)
            position = getattr(getattr(current, "diag", None), "statement_position", None)
            if isinstance(position, str) and position.isdigit():
                details.append(f"SQL statement character position: {position}")
            break
        for nested in (getattr(current, "orig", None), current.__cause__, current.__context__):
            if isinstance(nested, BaseException):
                pending.append(nested)
    return details


def _scope(owner: UUID, *, grouped: bool = False, campaign_id: int | None = None):
    links = select(ShortLink.id).where(
        ShortLink.owner_id == owner, ShortLink.status != "deleted",
    )
    if grouped:
        campaigns = select(Campaign.id).where(Campaign.owner_id == owner)
        if campaign_id is not None:
            campaigns = campaigns.where(Campaign.id == campaign_id)
        links = links.where(ShortLink.campaign_id.in_(campaigns))
    return links


def _clicks(links, dates, include_bots: bool):
    return select(ClickEvents).where(
        ClickEvents.short_link_id.in_(links),
        ClickEvents.clicked_at >= dates[2], ClickEvents.clicked_at < dates[3],
        ClickEvents.deep_link_action.in_(("none", "android_intent", "ios_interstitial")),
        True if include_bots else ClickEvents.is_bot.is_(False),
    )


def _check_report(
    db: Session, report: AllLinksAnalyticsOut, links, dates, include_bots: bool,
) -> None:
    clicks = _clicks(links, dates, include_bots).subquery()
    count = db.scalar(select(func.count()).select_from(clicks))
    assert report.total_clicks == count, "aggregate differs from independent count"
    assert report.include_bots == include_bots, "bot filter mismatched"
    assert sum(row.clicks for row in report.daily) == count, "daily sum mismatched"
    assert len(report.daily) == (dates[1] - dates[0]).days + 1, "daily range incomplete"
    for rows in (report.referrers, report.source_apps, report.countries,
                 report.devices.device_type, report.devices.os, report.devices.browser):
        assert sum(row.clicks for row in rows) == count, "dimension sum mismatched"
        assert len(rows) <= 22, "dimension limit exceeded"
    expected_bots = db.scalar(select(func.count()).select_from(
        _clicks(links, dates, True).where(ClickEvents.is_bot.is_(True)).subquery()
    ))
    assert report.known_bot_clicks == expected_bots, "known bot count mismatched"
    assert report.bot_clicks_excluded == (0 if include_bots else expected_bots)
    assert sum(row.app_routing_attempts for row in report.daily) == report.deep_link.eligible
    if report.deep_link.success_estimate is not None:
        assert 0 <= report.deep_link.success_estimate <= 100

    rankings = db.execute(
        select(clicks.c.short_link_id, func.count().label("n"))
        .group_by(clicks.c.short_link_id)
        .order_by(text("n DESC"), clicks.c.short_link_id)
        .limit(20)
    ).all()
    assert [(r.id, r.clicks) for r in report.top_links] == [
        (id_, n) for id_, n in rankings
    ], "rankings differ from independent query"


def _check_members(db: Session, report: CampaignAnalyticsOut, links, dates, bots: bool) -> None:
    _check_report(db, report, links, dates, bots)
    assert report.total_links == db.scalar(select(func.count()).select_from(links.subquery()))
    page_ids = list(db.scalars(links.order_by(ShortLink.id).limit(2)))
    assert [row.id for row in report.links] == page_ids[:1], "member page mismatched"
    assert report.next_after_id == (page_ids[0] if len(page_ids) == 2 else None)
    for row in report.links:
        assert row.clicks == db.scalar(select(func.count()).select_from(
            _clicks(select(ShortLink.id).where(ShortLink.id == row.id), dates, bots).subquery()
        )), "member row click count mismatched"


def _verify_owner(db: Session, owner: UUID, campaign: int | None, *, label: str) -> None:
    user = AuthenticatedUser(id=str(owner), email="read-only-check@invalid", email_verified=True)
    dates = report_range(None, None)
    all_links = _scope(owner)
    grouped = _scope(owner, grouped=True)
    for bots in (False, True):
        print(f"CHECK [{label}]: all-links (include_bots={bots})")
        args = dict(db=db, current_user=user, from_date=dates[0], to_date=dates[1], include_bots=bots)
        report = get_all_links_analytics(**args)
        _check_report(db, report, all_links, dates, bots)
        print(f"CHECK [{label}]: all campaigns (include_bots={bots})")
        groups = get_all_campaigns_report(**args, after_id=0, limit=1)
        _check_members(db, groups, grouped, dates, bots)
        if campaign is not None:
            print(f"CHECK [{label}]: selected campaign (include_bots={bots})")
            selected = get_campaign_report(campaign_id=campaign, **args, after_id=0, limit=1)
            assert selected.campaign_id == campaign
            _check_members(db, selected, _scope(owner, grouped=True, campaign_id=campaign), dates, bots)
    print(f"CHECK [{label}]: overview")
    overview = get_analytics_overview(db=db, current_user=user)
    overview_dates = report_range(overview.range.from_date, overview.range.to_date)
    matched = get_all_links_analytics(
        db=db, current_user=user, from_date=overview_dates[0], to_date=overview_dates[1],
        include_bots=False,
    )
    _check_report(db, matched, all_links, overview_dates, False)
    assert overview.total_clicks == matched.total_clicks
    assert overview.today_clicks == matched.daily[-1].clicks
    assert overview.yesterday_clicks == matched.daily[-2].clicks
    assert overview.daily == matched.daily[-7:]
    assert overview.top_links == matched.top_links[:3]
    assert overview.deep_link == matched.deep_link
    assert overview.total_links == db.scalar(select(func.count()).select_from(all_links.subquery()))
    assert overview.active_links + overview.disabled_links == overview.total_links
    assert overview.bio_page_views == db.scalar(
        select(func.count()).select_from(BioPageEvent)
        .join(BioProfile, BioProfile.id == BioPageEvent.bio_profile_id)
        .where(BioProfile.owner_id == owner, BioPageEvent.event_type == "page_view",
               BioPageEvent.is_bot.is_(False),
               BioPageEvent.occurred_at >= overview_dates[2],
               BioPageEvent.occurred_at < overview_dates[3])
    )
    for bots in (False, True):
        print(f"CHECK [{label}]: bio analytics (include_bots={bots})")
        bio = get_bio_analytics(db=db, current_user=user, from_date=dates[0],
                                to_date=dates[1], include_bots=bots)
        events = (
            select(BioPageEvent.event_type, func.count())
            .join(BioProfile, BioProfile.id == BioPageEvent.bio_profile_id)
            .where(BioProfile.owner_id == owner,
                   BioPageEvent.occurred_at >= dates[2],
                   BioPageEvent.occurred_at < dates[3],
                   True if bots else BioPageEvent.is_bot.is_(False))
            .group_by(BioPageEvent.event_type)
        )
        counts = dict(db.execute(events).all())
        assert bio.page_views == counts.get("page_view", 0)
        assert bio.block_clicks == counts.get("block_click", 0)
        assert bio.page_views == sum(row.page_views for row in bio.daily)
        assert bio.block_clicks == sum(row.block_clicks for row in bio.daily)
        for rows in (bio.referrers, bio.source_apps, bio.countries,
                     bio.devices.device_type, bio.devices.os):
            assert sum(row.views for row in rows) == bio.page_views
        assert sum(row.clicks for row in bio.blocks) + bio.unattributed_block_clicks == bio.block_clicks
        if not bots and bio.range == overview.range:
            assert bio.page_views == overview.bio_page_views
    print(f"PASS [{label}]: all-links, overview, all-campaigns and bio analytics (both bot filters)")
    if matched.total_clicks == 0:
        print(f"NOTE [{label}]: no non-bot link clicks in the 30-day window")
    if campaign is not None:
        print("PASS: selected campaign, member page and rankings")


def main() -> int:
    # Disable potentially sensitive exception detail from lower-level route loggers.
    logging.disable(logging.CRITICAL)
    try:
        print("CHECK: PostgreSQL connection")
        with engine.connect() as connection, connection.begin():
            print("CHECK: read-only transaction")
            connection.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"))
            connection.execute(text("SET LOCAL statement_timeout = '5s'"))
            with Session(bind=connection) as db:
                assert db.scalar(text("SHOW transaction_read_only")) == "on"
                if not _preflight_schema(db):
                    return 1
                print("CHECK: sample resource owners")
                sample = db.execute(select(Campaign.owner_id, Campaign.id).order_by(Campaign.id).limit(1)).first()
                owner = db.scalar(select(ShortLink.owner_id).where(
                    ShortLink.owner_id.is_not(None), ShortLink.status != "deleted",
                ).order_by(ShortLink.id).limit(1))
                bio_owner = db.scalar(select(BioProfile.owner_id).order_by(BioProfile.id).limit(1))
                if sample:
                    _verify_owner(db, sample.owner_id, sample.id, label="existing campaign owner")
                if owner is not None and (not sample or sample.owner_id != owner):
                    _verify_owner(db, owner, None, label="existing link owner")
                if bio_owner is not None and bio_owner != owner and (not sample or bio_owner != sample.owner_id):
                    _verify_owner(db, bio_owner, None, label="existing bio owner")
                empty = uuid4()
                _verify_owner(db, empty, None, label="empty scope")
                if sample:
                    stranger = AuthenticatedUser(id=str(empty), email="read-only-check@invalid",
                                                 email_verified=True)
                    print("CHECK: foreign campaign isolation")
                    try:
                        get_campaign_report(campaign_id=sample.id, db=db, current_user=stranger,
                                            from_date=None, to_date=None,
                                            include_bots=False, after_id=0, limit=1)
                    except HTTPException as error:
                        assert error.status_code == 404
                    else:
                        raise AssertionError("foreign campaign was not rejected")
                    print("PASS: foreign campaign is not disclosed")
                if not sample:
                    print("SKIP: no existing campaign to verify selected campaign data")
                if owner is None and not sample and bio_owner is None:
                    print("SKIP: no existing owner with links/campaigns/bio profiles; only empty scope checked")
        return 0
    except AssertionError as error:
        print("FAIL: analytics assertion", str(error))
        return 1
    except Exception as error:
        for line in _safe_error_details(error):
            print(line)
        return 1
    finally:
        engine.dispose()
        logging.disable(logging.NOTSET)


if __name__ == "__main__":
    raise SystemExit(main())
