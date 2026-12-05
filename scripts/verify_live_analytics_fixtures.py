"""Exercise populated AN-02b/c/d SQL against PostgreSQL using session-local fixtures.

Run explicitly on the development database:
    uv run python -m scripts.verify_live_analytics_fixtures

Only temporary relations are created/inserted. They shadow the real tables in
this connection; the original schema and rows are not changed. The transaction
is always rolled back. No auth tables, sequences or migrations are touched.
This checks report SQL, not persistent FK constraints or HTTP authentication.
"""

import logging
from datetime import timedelta
from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.analytics import report_range
from app.auth.tokens import AuthenticatedUser
from app.database import engine
from app.routes import get_all_links_analytics, get_analytics_overview
from app.routes_bio import get_bio_analytics
from app.routes_campaigns import get_all_campaigns_report, get_campaign_report
from scripts.verify_live_analytics import (
    _REQUIRED_COLUMNS,
    _preflight_schema,
    _safe_error_details,
    _verify_owner,
)

OWNER = UUID("00000000-0000-0000-0000-000000000001")
OTHER = UUID("00000000-0000-0000-0000-000000000002")


def _temporary_tables(db: Session) -> None:
    # No defaults, foreign keys, triggers or sequence references are copied.
    # WITH NO DATA copies only column types; no application rows are copied.
    # The identifiers come exclusively from the fixed resource allowlist.
    for table in _REQUIRED_COLUMNS:
        db.execute(text(
            f"CREATE TEMP TABLE {table} ON COMMIT DROP AS "
            f"SELECT * FROM {table} WITH NO DATA"
        ))
    for table in _REQUIRED_COLUMNS:
        assert db.scalar(text("""
            SELECT to_regclass(:name) = to_regclass(:temp_name)
              AND to_regclass(:temp_name) IS NOT NULL
        """), {"name": table, "temp_name": f"pg_temp.{table}"}), (
            f"temporary table shadowing failed: {table}"
        )


def _seed(db: Session, dates) -> None:
    # Every write is explicitly qualified with pg_temp, never a persistent table.
    db.execute(text("""
        INSERT INTO pg_temp.campaigns (id, owner_id, name)
        VALUES (1, :owner, 'Launch'), (2, :other, 'Private'), (3, :owner, 'Second')
    """), {"owner": OWNER, "other": OTHER})
    db.execute(text("""
        INSERT INTO pg_temp.short_links
            (id, owner_id, campaign_id, short_code, title, status)
        VALUES
            (1, :owner, 1, 'fixture1', 'Video', 'active'),
            (2, :owner, 1, 'fixture2', 'Playlist', 'disabled'),
            (3, :owner, 1, 'fixture3', 'Idle', 'active'),
            (4, :owner, NULL, 'fixture4', 'Ungrouped', 'active'),
            (5, :owner, 1, 'fixture5', 'Deleted', 'deleted'),
            (6, :other, 2, 'fixture6', 'Private', 'active'),
            (7, NULL, 1, 'fixture7', 'Legacy', 'active'),
            (8, :owner, 3, 'fixture8', 'Second', 'active')
    """), {"owner": OWNER, "other": OTHER})

    start, end = dates[2:]
    today = end - timedelta(days=1)
    yesterday = today - timedelta(days=1)
    events = []

    def add(link_id, when, action="none", *, bot=False, host=None, campaign=None):
        events.append(dict(id=len(events) + 1, link_id=link_id, when=when,
                           action=action, bot=bot, host=host, campaign=campaign))

    for i in range(25):
        # Historical campaign snapshot intentionally differs from current membership.
        add(1, today, "android_intent" if i == 0 else "none",
            host=f"source-{i:02d}.example", campaign=3)
    add(1, today, bot=True)
    add(1, today, "web_fallback")
    add(1, today, "interstitial_tap")
    add(1, start - timedelta(microseconds=1))
    add(1, end)
    add(2, yesterday, "ios_interstitial")
    add(2, today - timedelta(microseconds=1))
    add(4, today)
    add(8, yesterday)
    for link_id in (5, 6, 7):
        add(link_id, today)
    db.execute(text("""
        INSERT INTO pg_temp.click_events
            (id, short_link_id, clicked_at, deep_link_action, is_bot, referrer_host,
             campaign_id, source_app, device_type, os, browser, country)
        VALUES (:id, :link_id, :when, :action, :bot, :host,
                :campaign, 'instagram', 'mobile', 'android', 'webview', 'IN')
    """), events)
    db.execute(text("""
        INSERT INTO pg_temp.bio_profiles (id, owner_id, username)
        VALUES (1, :owner, 'fixture-owner'), (2, :other, 'fixture-other')
    """), {"owner": OWNER, "other": OTHER})
    db.execute(text("""
        INSERT INTO pg_temp.bio_blocks (id, profile_id, type, title, is_visible)
        VALUES (1, 1, 'link', 'Video', true), (2, 1, 'link', 'Hidden', false),
               (3, 1, 'link', 'Idle', true), (4, 2, 'link', 'Private', true)
    """))
    db.execute(text("""
        INSERT INTO pg_temp.bio_page_events
            (id, bio_profile_id, occurred_at, event_type, is_bot, block_id, referrer_host)
        VALUES (1, 1, :today, 'page_view', false, NULL, 'instagram.com'),
               (2, 1, :yesterday, 'page_view', false, NULL, NULL),
               (3, 1, :today, 'page_view', true, NULL, 'bot.example'),
               (4, 1, :today, 'block_click', false, 1, NULL),
               (5, 1, :today, 'block_click', false, 1, NULL),
               (6, 1, :today, 'block_click', false, 2, NULL),
               (7, 1, :today, 'block_click', false, NULL, NULL),
               (8, 1, :today, 'block_click', false, 4, NULL),
               (9, 1, :today, 'block_click', true, 1, NULL),
               (10, 1, :before, 'page_view', false, NULL, NULL),
               (11, 1, :end, 'page_view', false, NULL, NULL)
    """), {"today": today, "yesterday": yesterday,
           "before": start - timedelta(microseconds=1), "end": end})
    # A second profile makes top-N/Other and tenant scoping testable.
    db.execute(text("""
        INSERT INTO pg_temp.bio_page_events
            (id, bio_profile_id, occurred_at, event_type, is_bot, referrer_host)
        VALUES (:id, 2, :today, 'page_view', false, :host)
    """), [{"id": 100 + i, "today": today, "host": f"bio-{i:02d}.example"}
           for i in range(25)])
    db.execute(text("""
        INSERT INTO pg_temp.bio_blocks (id, profile_id, type, title, is_visible)
        VALUES (:id, 2, 'link', 'Secondary fixture', true)
    """), [{"id": 100 + i} for i in range(25)])
    db.execute(text("""
        INSERT INTO pg_temp.bio_page_events
            (id, bio_profile_id, occurred_at, event_type, is_bot, block_id)
        VALUES (:id, 2, :today, 'block_click', false, :block_id)
    """), [{"id": 200 + i, "today": today, "block_id": 100 + i} for i in range(25)])


def _assert_fixtures(db: Session, dates) -> None:
    user = AuthenticatedUser(id=str(OWNER), email="fixture@invalid", email_verified=True)
    args = dict(db=db, current_user=user, from_date=dates[0], to_date=dates[1])
    _verify_owner(db, OWNER, 1, label="temporary fixture owner")

    report = get_all_links_analytics(**args, include_bots=False)
    assert report.total_clicks == 29
    assert report.known_bot_clicks == report.bot_clicks_excluded == 1
    assert report.daily[-1].clicks == 26 and report.daily[-2].clicks == 3
    assert report.deep_link.success_estimate == 50.0
    assert report.referrers[-1].is_other and report.referrers[-1].clicks == 5
    assert get_all_links_analytics(**args, include_bots=True).total_clicks == 30

    overview = get_analytics_overview(db=db, current_user=user)
    assert (overview.total_links, overview.active_links, overview.disabled_links) == (5, 4, 1)
    assert overview.bio_page_views == 2
    assert [row.id for row in overview.top_links] == [1, 2, 4]

    groups = get_all_campaigns_report(**args, include_bots=False, after_id=0, limit=1)
    assert groups.total_clicks == 28 and groups.total_links == 4
    selected = get_campaign_report(campaign_id=1, **args, include_bots=False, after_id=0, limit=2)
    assert selected.total_clicks == 27 and selected.total_links == 3
    assert [(row.id, row.clicks) for row in selected.links] == [(1, 25), (2, 2)]
    assert selected.next_after_id == 2
    page2 = get_campaign_report(campaign_id=1, **args, include_bots=False, after_id=2, limit=2)
    assert [(row.id, row.clicks) for row in page2.links] == [(3, 0)]
    assert page2.next_after_id is None and page2.total_clicks == 27
    for campaign_id in (2, 999):
        try:
            get_campaign_report(campaign_id=campaign_id, **args, include_bots=False, after_id=0, limit=25)
        except HTTPException as error:
            assert error.status_code == 404
        else:
            raise AssertionError("foreign/missing campaign was disclosed")
    print("PASS: fixture totals, bot filtering, bounds, funnel, lifecycle, current membership, pagination and tenant isolation")
    print("CHECK: populated bio analytics fixture assertions")
    bio = get_bio_analytics(**args, include_bots=False)
    assert bio.profile_id == 1 and bio.page_views == 2 and bio.block_clicks == 5
    assert bio.engagement_rate == 250
    assert bio.known_bot_views == bio.bot_views_excluded == 1
    assert bio.known_bot_block_clicks == bio.bot_block_clicks_excluded == 1
    assert bio.daily[-1].page_views == 1 and bio.daily[-2].page_views == 1
    assert bio.daily[-1].block_clicks == 5
    assert [(row.id, row.clicks) for row in bio.blocks] == [(1, 2), (2, 1), (3, 0)]
    assert bio.blocks[0].ctr == 100 and bio.blocks[0].share_percent == 40
    assert not bio.blocks[1].is_visible and bio.unattributed_block_clicks == 2
    assert [row.id for row in bio.top_blocks] == [1, 2]
    included = get_bio_analytics(**args, include_bots=True)
    assert included.page_views == 3 and included.block_clicks == 6
    assert included.bot_views_excluded == included.bot_block_clicks_excluded == 0
    other = AuthenticatedUser(id=str(OTHER), email="fixture@invalid", email_verified=True)
    other_report = get_bio_analytics(db=db, current_user=other, from_date=dates[0],
                                     to_date=dates[1], include_bots=False)
    assert other_report.page_views == 25 and other_report.block_clicks == 25
    assert other_report.referrers[-1].is_other and other_report.referrers[-1].views == 5
    assert [row.id for row in other_report.top_blocks] == list(range(100, 120))
    assert len(other_report.blocks) == 26 and other_report.blocks[-1].id == 4
    stranger = AuthenticatedUser(id=str(uuid4()), email="fixture@invalid", email_verified=True)
    empty = get_bio_analytics(db=db, current_user=stranger, from_date=dates[0],
                              to_date=dates[1], include_bots=False)
    assert empty.profile_id is None and empty.engagement_rate is None
    assert empty.page_views == empty.block_clicks == 0 and len(empty.daily) == 30
    print("PASS: bio views, block clicks, CTR, bot filters, deleted/hidden blocks, buckets and owner isolation")



def main() -> int:
    logging.disable(logging.CRITICAL)
    try:
        print("CHECK: PostgreSQL connection for temporary fixtures")
        with engine.connect() as connection:
            # Explicit rollback on success AND failure; no DDL/DML against
            # persistent tables is performed from this script.
            tx = connection.begin()
            try:
                connection.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ"))
                connection.execute(text("SET LOCAL statement_timeout = '5s'"))
                with Session(bind=connection) as db:
                    if not _preflight_schema(db):
                        return 1
                    print("CHECK: create session-local temporary tables")
                    _temporary_tables(db)
                    dates = report_range(None, None)
                    print("CHECK: populate temporary tables")
                    _seed(db, dates)
                    _assert_fixtures(db, dates)
            finally:
                if tx.is_active:
                    tx.rollback()
        print("PASS: temporary fixture transaction rolled back; no application data written")
        return 0
    except AssertionError as error:
        print("FAIL: temporary fixture assertion:", str(error))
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
