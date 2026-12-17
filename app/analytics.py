"""Bounded, owner-authorized smart-link analytics (AN-02a/b/c).

For per-link reports the caller resolves the owned link first. A single SQL statement
gives every breakdown the same PostgreSQL snapshot, even during concurrent taps.
"""

from collections.abc import Sequence
from datetime import date, datetime, time, timedelta, timezone
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.engine import Row
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import TextClause

from app.models import ShortLink
from app.schemas import (
    AllLinksAnalyticsOut,
    AnalyticsOut,
    CampaignAnalyticsOut,
    CampaignLinkAnalyticsOut,
    OverviewAnalyticsOut,
    RankedLinkOut,
    SmartLinkAnalyticsOut,
)

REPORT_ZONE = ZoneInfo("Asia/Kolkata")
MAX_DAYS = 92
TOP_LIMIT = 20

# These identifiers are fixed server-side, never supplied by a request.
DIMENSIONS = {
    "referrers": "referrer_host",
    "source_apps": "source_app",
    "device_type": "device_type",
    "os": "os",
    "browser": "browser",
    "countries": "country",
}


def report_range(start: date | None, end: date | None) -> tuple[date, date, datetime, datetime]:
    """Inclusive local dates become a half-open UTC interval."""
    if start is None and end is None:
        end = datetime.now(REPORT_ZONE).date()
        start = end - timedelta(days=29)
    if (
        start is None or end is None or start < date(2, 1, 1)
        or end == date.max or not 1 <= (end - start).days + 1 <= MAX_DAYS
    ):
        raise HTTPException(
            status_code=422,
            detail="Provide both from and to dates in ascending order, spanning at most 92 days.",
        )
    utc_start = datetime.combine(start, time.min, REPORT_ZONE).astimezone(timezone.utc)
    utc_end = datetime.combine(end + timedelta(days=1), time.min, REPORT_ZONE).astimezone(timezone.utc)
    return start, end, utc_start, utc_end


# Every branch reads the same filtered event snapshot. Only the known top 20
# keys and the unknown bucket are returned; Other is calculated from the total.
_bucket_queries = [
    f"""(SELECT '{name}' AS kind, {column} AS label, count(*) AS clicks, 0 AS attempts
         FROM clicks WHERE {column} IS NOT NULL GROUP BY {column}
         ORDER BY count(*) DESC, {column} LIMIT {TOP_LIMIT})
         UNION ALL
         SELECT '{name}', NULL, count(*), 0 FROM clicks WHERE {column} IS NULL
         HAVING count(*) > 0"""
    for name, column in DIMENSIONS.items()
]

_LINK_SCOPE = """
    WITH scoped AS (
        SELECT short_link_id, clicked_at, referrer_host, source_app, device_type,
               os, browser, country, is_bot, deep_link_action
        FROM click_events
        WHERE short_link_id = :link_id AND clicked_at >= :start AND clicked_at < :end
    )
"""

_OWNER_SCOPE = """
    WITH owned_links AS (
        SELECT id, short_code, title, status FROM short_links
        WHERE owner_id = :owner_id AND status != 'deleted'
    ), scoped AS (
        SELECT e.short_link_id, e.clicked_at, e.referrer_host, e.source_app,
               e.device_type, e.os, e.browser, e.country, e.is_bot, e.deep_link_action
        FROM click_events e JOIN owned_links l ON l.id = e.short_link_id
        WHERE e.clicked_at >= :start AND e.clicked_at < :end
    )
"""

_CAMPAIGN_SCOPE = """
    WITH owned_campaigns AS (
        SELECT id, name FROM campaigns
        WHERE owner_id = :owner_id
          AND (CAST(:campaign_id AS integer) IS NULL OR id = :campaign_id)
    ), owned_links AS (
        SELECT l.id, l.short_code, l.title, l.campaign_id
        FROM short_links l JOIN owned_campaigns c ON c.id = l.campaign_id
        WHERE l.owner_id = :owner_id AND l.status != 'deleted'
    ), scoped AS (
        SELECT e.short_link_id, e.clicked_at, e.referrer_host, e.source_app,
               e.device_type, e.os, e.browser, e.country, e.is_bot, e.deep_link_action
        FROM click_events e JOIN owned_links l ON l.id = e.short_link_id
        WHERE e.clicked_at >= :start AND e.clicked_at < :end
    )
"""

_REPORT_CTES = """,
    filtered AS (
        SELECT * FROM scoped WHERE :include_bots OR NOT is_bot
    ), clicks AS (
        SELECT * FROM filtered WHERE deep_link_action IN ('none', 'android_intent', 'ios_interstitial')
    )
"""

_REPORT_ROWS = """
    SELECT 'daily' AS kind,
           CAST(CAST(timezone('Asia/Kolkata', clicked_at) AS date) AS text) AS label,
           count(*) AS clicks,
           count(*) FILTER (WHERE deep_link_action IN ('android_intent', 'ios_interstitial')) AS attempts
    FROM clicks GROUP BY CAST(timezone('Asia/Kolkata', clicked_at) AS date)
    UNION ALL
    SELECT 'action', deep_link_action, count(*), 0 FROM filtered GROUP BY deep_link_action
    UNION ALL
    SELECT 'bots', NULL, count(*), 0 FROM scoped
    WHERE is_bot AND deep_link_action IN ('none', 'android_intent', 'ios_interstitial')
    UNION ALL
    SELECT 'web', NULL, count(*), 0 FROM clicks WHERE deep_link_action = 'none' AND NOT is_bot
"""

_BREAKDOWN_ROWS = "\nUNION ALL\n" + "\nUNION ALL\n".join(_bucket_queries)
_REPORT_SQL = text(_LINK_SCOPE + _REPORT_CTES + _REPORT_ROWS + _BREAKDOWN_ROWS)

# Rankings are grouped by stable link ID (titles may be duplicated).
# Use a bounded result ordered by count and then ID to break ties.
_RANK_ROWS = """
    SELECT 'top_link', NULL, ranked.clicks, 0, l.id, l.short_code, l.title
    FROM (
        SELECT short_link_id, count(*) AS clicks FROM clicks
        GROUP BY short_link_id ORDER BY count(*) DESC, short_link_id LIMIT :rank_limit
    ) ranked JOIN owned_links l ON l.id = ranked.short_link_id
"""

_OVERVIEW_ROWS = """
    UNION ALL
    SELECT 'inventory', status, count(*), 0, NULL, NULL, NULL
    FROM owned_links GROUP BY status
    UNION ALL
    SELECT 'bio_views', NULL, count(*), 0, NULL, NULL, NULL
    FROM bio_page_events e JOIN bio_profiles p ON p.id = e.bio_profile_id
    WHERE p.owner_id = :owner_id AND e.event_type = 'page_view' AND NOT e.is_bot
      AND e.occurred_at >= :start AND e.occurred_at < :end
"""


# The complete report totals and top rankings do not depend on the page.
# A bounded page of current member links includes links with no events.
_CAMPAIGN_ROWS = """
    UNION ALL
    SELECT 'campaign', NULL, 0, 0, id, NULL, name
    FROM owned_campaigns WHERE id = :campaign_id
    UNION ALL
    SELECT 'link_count', NULL, count(*), 0, NULL, NULL, NULL
    FROM owned_links
    UNION ALL
    SELECT 'member', CAST(l.campaign_id AS text), count(c.short_link_id), 0,
           l.id, l.short_code, l.title
    FROM (
        SELECT id, campaign_id, short_code, title FROM owned_links
        WHERE id > :after_id ORDER BY id LIMIT :page_size
    ) l LEFT JOIN clicks c ON c.short_link_id = l.id
    GROUP BY l.id, l.campaign_id, l.short_code, l.title
"""


def _owner_report_sql(
    overview: bool, *, campaign: bool = False,
) -> TextClause:
    # Overview needs no dimensional breakdowns. Both variants use a single
    # statement snapshot for totals, daily points and ranking metadata.
    report_rows = _REPORT_ROWS if overview else _REPORT_ROWS + _BREAKDOWN_ROWS
    return text(
        (_CAMPAIGN_SCOPE if campaign else _OWNER_SCOPE) + _REPORT_CTES + ", report_rows AS (" + report_rows + ")"
        + " SELECT *, NULL::integer AS link_id, NULL::text AS short_code,"
          " NULL::text AS title FROM report_rows UNION ALL "
        + _RANK_ROWS + (_OVERVIEW_ROWS if overview else _CAMPAIGN_ROWS if campaign else "")
    )


_ALL_LINKS_SQL = _owner_report_sql(overview=False)
_OVERVIEW_SQL = _owner_report_sql(overview=True)
_CAMPAIGN_SQL = _owner_report_sql(overview=False, campaign=True)


# The export augments the same campaign statement with untruncated daily
# dimensions and funnel counts. Every row uses the same report snapshot.
_CAMPAIGN_EXPORT_SQL = text(_CAMPAIGN_SQL.text + """
    UNION ALL
    SELECT 'export_day', timezone('Asia/Kolkata', clicked_at)::date::text,
           count(DISTINCT referrer_host),
           count(*) FILTER (WHERE deep_link_action IN ('android_intent', 'ios_interstitial')),
           NULL, NULL, NULL
    FROM clicks GROUP BY 2
    UNION ALL
    SELECT 'export_fallback', timezone('Asia/Kolkata', clicked_at)::date::text,
           count(*), 0, NULL, NULL, NULL
    FROM filtered WHERE deep_link_action = 'web_fallback' GROUP BY 2
    UNION ALL
    (SELECT DISTINCT ON (day) 'export_source', day, 0, 0, NULL, source_app, NULL
    FROM (
        SELECT timezone('Asia/Kolkata', clicked_at)::date::text AS day, source_app, count(*) AS n
        FROM clicks WHERE source_app IS NOT NULL GROUP BY 1, 2
    ) sources ORDER BY day, n DESC, source_app)
""")


def link_report(
    db: Session,
    link: ShortLink,
    dates: tuple[date, date, datetime, datetime],
    include_bots: bool,
) -> AnalyticsOut:
    _, _, utc_start, utc_end = dates
    rows = db.execute(_REPORT_SQL, {
        "link_id": link.id, "start": utc_start, "end": utc_end, "include_bots": include_bots,
    }).all()

    report = _parse_report(rows, dates, include_bots)
    return AnalyticsOut(
        **report.model_dump(by_alias=True),
        short_code=link.short_code, original_url=link.original_url, created_at=link.created_at,
    )


def _parse_report(
    rows: Sequence[Row],
    dates: tuple[date, date, datetime, datetime],
    include_bots: bool,
    *,
    include_breakdowns: bool = True,
) -> SmartLinkAnalyticsOut:
    start, end, _, _ = dates
    daily = {
        start + timedelta(days=offset): {"clicks": 0, "app_routing_attempts": 0}
        for offset in range((end - start).days + 1)
    }
    buckets: dict[str, list[dict]] = {name: [] for name in DIMENSIONS}
    actions: dict[str, int] = {}
    known_bots = web = 0
    for row in rows:
        kind, label, count, attempts = row[:4]
        if kind == "daily":
            daily[date.fromisoformat(label)] = {"clicks": count, "app_routing_attempts": attempts}
        elif kind == "action":
            actions[label] = count
        elif kind == "bots":
            known_bots = count
        elif kind == "web":
            web = count
        elif kind in buckets:
            buckets[kind].append({"label": label, "clicks": count})

    total = sum(day["clicks"] for day in daily.values())
    for entries in buckets.values() if include_breakdowns else ():
        entries.sort(key=lambda item: (-item["clicks"], item["label"] or ""))
        remainder = total - sum(item["clicks"] for item in entries)
        if remainder:
            entries.append({"label": "Other", "clicks": remainder, "is_other": True})

    android = actions.get("android_intent", 0)
    ios = actions.get("ios_interstitial", 0)
    fallback = actions.get("web_fallback", 0)
    eligible = android + ios
    # Beacons are uncorrelated, and may be repeated or arrive across range
    # boundaries. This is a bounded estimate, never a verified app open.
    estimate = round(100 * max(0, eligible - fallback) / eligible, 2) if eligible else None

    def breakdown(name: str, key: str) -> list[dict]:
        return [{key: entry["label"], "clicks": entry["clicks"], "is_other": entry.get("is_other", False)}
                for entry in buckets[name]]

    return SmartLinkAnalyticsOut(
        range={"from": start, "to": end, "timezone": "Asia/Kolkata"},
        include_bots=include_bots, total_clicks=total, known_bot_clicks=known_bots,
        bot_clicks_excluded=0 if include_bots else known_bots,
        daily=[{"date": day, **counts} for day, counts in daily.items()],
        referrers=breakdown("referrers", "host"), source_apps=breakdown("source_apps", "app"),
        devices={name: breakdown(name, "label") for name in ("device_type", "os", "browser")},
        countries=breakdown("countries", "country"),
        deep_link={"eligible": eligible, "android_intent": android, "ios_interstitial": ios,
                   "interstitial_tap": actions.get("interstitial_tap", 0), "web_fallback": fallback,
                   "direct_web_redirects": web, "success_estimate": estimate},
        definitions={
            "total_clicks": "Recorded requests, not unique people; funnel beacons never count as clicks.",
            "known_bot_clicks": "Recorded requests classified as bots, regardless of inclusion.",
            "deep_link": "Intent and interstitial counts are app-routing attempts, not confirmed app opens.",
            "success_estimate": "Estimated percentage of routing attempts minus recorded web fallbacks, clamped to 0–100; uncorrelated beacons cannot confirm app opens.",
            "direct_web_redirects": "Non-bot requests with no app-routing action.",
            "countries": "Approximate infrastructure-supplied country; null means unknown.",
            "range": "Inclusive Asia/Kolkata calendar dates; UTC storage; recent data may be incomplete.",
        },
    )


def _ranked_links(rows: Sequence[Row]) -> list[RankedLinkOut]:
    links = [
        RankedLinkOut(id=row.link_id, short_code=row.short_code,
                      title=row.title, clicks=row.clicks)
        for row in rows if row.kind == "top_link"
    ]
    return sorted(links, key=lambda link: (-link.clicks, link.id))


def all_links_report(
    db: Session,
    owner_id: UUID,
    dates: tuple[date, date, datetime, datetime],
    include_bots: bool,
) -> AllLinksAnalyticsOut:
    _, _, utc_start, utc_end = dates
    rows = db.execute(_ALL_LINKS_SQL, {
        "owner_id": owner_id, "start": utc_start, "end": utc_end,
        "include_bots": include_bots, "rank_limit": TOP_LIMIT,
    }).all()
    report = _parse_report(rows, dates, include_bots)
    report.definitions["scope"] = "Current active and disabled smart links; deleted and ownerless links excluded."
    report.definitions["top_links"] = "Up to 20 links with recorded clicks, ranked by count; ties by link ID."
    return AllLinksAnalyticsOut(**report.model_dump(by_alias=True), top_links=_ranked_links(rows))


def overview_report(db: Session, owner_id: UUID) -> OverviewAnalyticsOut:
    dates = report_range(None, None)
    _, _, utc_start, utc_end = dates
    rows = db.execute(_OVERVIEW_SQL, {
        "owner_id": owner_id, "start": utc_start, "end": utc_end,
        "include_bots": False, "rank_limit": 3,
    }).all()
    report = _parse_report(rows, dates, False, include_breakdowns=False)
    inventory = {row.label: row.clicks for row in rows if row.kind == "inventory"}
    bio_views = next((row.clicks for row in rows if row.kind == "bio_views"), 0)
    definitions = {
        **report.definitions,
        "total_links": "Current active and disabled smart links; deleted and ownerless links excluded.",
        "total_clicks": "Recorded requests across current active and disabled links in the last 30 calendar days; known bots and funnel beacons excluded.",
        "bio_page_views": "Recorded non-bot page views in the same 30-day range, not unique people; block clicks excluded.",
        "daily": "Last seven Asia/Kolkata calendar days including today; today may be incomplete.",
        "top_links": "Up to three links with recorded clicks in the 30-day range; ties by link ID.",
        "today_clicks": "Recorded clicks today in Asia/Kolkata; partial day.",
        "yesterday_clicks": "Recorded clicks on the previous Asia/Kolkata calendar day.",
    }
    return OverviewAnalyticsOut(
        range=report.range, total_links=sum(inventory.values()),
        active_links=inventory.get("active", 0), disabled_links=inventory.get("disabled", 0),
        total_clicks=report.total_clicks, bio_page_views=bio_views,
        today_clicks=report.daily[-1].clicks, yesterday_clicks=report.daily[-2].clicks,
        daily=report.daily[-7:], top_links=_ranked_links(rows), deep_link=report.deep_link,
        include_bots=False, known_bot_clicks=report.known_bot_clicks,
        bot_clicks_excluded=report.bot_clicks_excluded,
        definitions=definitions,
    )


def campaign_report(
    db: Session,
    owner_id: UUID,
    campaign_id: int | None,
    dates: tuple[date, date, datetime, datetime],
    include_bots: bool,
    after_id: int,
    limit: int,
) -> CampaignAnalyticsOut:
    """Report current campaign membership, not historical event attribution."""
    rows = _campaign_rows(db, owner_id, campaign_id, dates, include_bots, after_id, limit)
    return _campaign_result(rows, campaign_id, dates, include_bots, limit)


def _campaign_rows(
    db: Session, owner_id: UUID, campaign_id: int | None,
    dates: tuple[date, date, datetime, datetime], include_bots: bool,
    after_id: int, limit: int, *, export: bool = False,
) -> Sequence[Row]:
    _, _, utc_start, utc_end = dates
    return db.execute(_CAMPAIGN_EXPORT_SQL if export else _CAMPAIGN_SQL, {
        "owner_id": owner_id, "campaign_id": campaign_id,
        "start": utc_start, "end": utc_end, "include_bots": include_bots,
        "rank_limit": TOP_LIMIT, "after_id": after_id, "page_size": limit + 1,
    }).all()


def _campaign_result(
    rows: Sequence[Row], campaign_id: int | None,
    dates: tuple[date, date, datetime, datetime], include_bots: bool, limit: int,
) -> CampaignAnalyticsOut:
    # Resolve campaign ownership and metadata in the same statement snapshot.
    # A missing campaign and a campaign of another user look identical.
    campaign = next((row for row in rows if row.kind == "campaign"), None)
    if campaign_id is not None and campaign is None:
        raise HTTPException(status_code=404, detail="Campaign not found.")

    report = _parse_report(rows, dates, include_bots)
    members = sorted(
        (CampaignLinkAnalyticsOut(
            id=row.link_id, short_code=row.short_code, title=row.title,
            clicks=row.clicks, campaign_id=int(row.label),
        ) for row in rows if row.kind == "member"),
        key=lambda link: link.id,
    )
    page = members[:limit]
    report.definitions.update({
        "scope": "Current active and disabled links assigned to the selected owned campaign(s); deleted, ownerless and ungrouped links excluded.",
        "campaign_membership": "All retained events in the selected period follow the link's current campaign membership, not its campaign at click time.",
        "top_links": "Up to 20 links with recorded clicks, ranked by count; ties by link ID.",
        "links": "Current member links by ascending ID, including zero-click links; pagination does not change aggregate totals.",
        "total_links": "Current member link count, independent of the selected date range.",
    })
    return CampaignAnalyticsOut(
        **report.model_dump(by_alias=True),
        campaign_id=campaign_id, campaign_name=campaign.title if campaign else None,
        total_links=next((row.clicks for row in rows if row.kind == "link_count"), 0),
        top_links=_ranked_links(rows),
        links=page, next_after_id=page[-1].id if len(members) > limit else None,
    )


def campaign_export(
    db: Session, owner_id: UUID, campaign_id: int | None,
    dates: tuple[date, date, datetime, datetime], include_bots: bool,
) -> tuple[CampaignAnalyticsOut, list[tuple]]:
    limit = 1000
    rows = _campaign_rows(db, owner_id, campaign_id, dates, include_bots, 0, limit, export=True)
    report = _campaign_result(rows, campaign_id, dates, include_bots, limit)
    if report.next_after_id is not None:
        raise HTTPException(status_code=422, detail="CSV export supports at most 1000 campaign links.")

    days = {row.label: (row.clicks, row.attempts) for row in rows if row.kind == "export_day"}
    fallbacks = {row.label: row.clicks for row in rows if row.kind == "export_fallback"}
    sources = {row.label: row.short_code for row in rows if row.kind == "export_source"}
    daily = []
    for day in report.daily:
        label = day.date.isoformat()
        referrers, attempts = days.get(label, (0, 0))
        estimate = round(100 * max(0, attempts - fallbacks.get(label, 0)) / attempts, 2) if attempts else None
        daily.append((label, day.clicks, referrers, sources.get(label), estimate))
    return report, daily
