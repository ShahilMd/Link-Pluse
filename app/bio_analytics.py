"""AN-02d — owner-scoped bio reports over recorded page and block events.

Keep page views and block clicks separate. Traffic breakdowns are based on
views only; block clicks may exceed views and do not identify unique visitors.
"""

from datetime import date, datetime, timedelta
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.analytics import TOP_LIMIT
from app.schemas import BioAnalyticsOut, BioBlockAnalyticsOut
from app.schemas_bio import MAX_BLOCKS

_DIMENSIONS = {
    "referrers": "referrer_host",
    "source_apps": "source_app",
    "device_type": "device_type",
    "os": "os",
    "countries": "country",
}

# Server-defined identifiers only. The unknown bucket is separate from the
# known top N; the parser derives Other from the full view count.
_BUCKET_ROWS = "\nUNION ALL\n".join(
    f"""(SELECT '{kind}', {column}, count(*), 0 FROM views
         WHERE {column} IS NOT NULL GROUP BY {column}
         ORDER BY count(*) DESC, {column} LIMIT {TOP_LIMIT})
        UNION ALL
        SELECT '{kind}', NULL, count(*), 0 FROM views
        WHERE {column} IS NULL HAVING count(*) > 0"""
    for kind, column in _DIMENSIONS.items()
)

_BIO_SQL = text("""
    WITH owned_profile AS (
        SELECT id, username FROM bio_profiles WHERE owner_id = :owner_id
    ), scoped AS (
        SELECT e.occurred_at, e.event_type, e.block_id, e.is_bot,
               e.referrer_host, e.source_app, e.device_type, e.os, e.country
        FROM bio_page_events e JOIN owned_profile p ON p.id = e.bio_profile_id
        WHERE e.occurred_at >= :start AND e.occurred_at < :end
          AND e.event_type IN ('page_view', 'block_click')
    ), filtered AS (
        SELECT * FROM scoped WHERE :include_bots OR NOT is_bot
    ), views AS (
        SELECT * FROM filtered WHERE event_type = 'page_view'
    ), block_counts AS (
        SELECT block_id, count(*) AS clicks FROM filtered
        WHERE event_type = 'block_click' GROUP BY block_id
    ), report_rows AS (
        SELECT 'daily' AS kind,
               CAST(CAST(timezone('Asia/Kolkata', occurred_at) AS date) AS text) AS label,
               count(*) FILTER (WHERE event_type = 'page_view') AS views,
               count(*) FILTER (WHERE event_type = 'block_click') AS clicks
        FROM filtered GROUP BY CAST(timezone('Asia/Kolkata', occurred_at) AS date)
        UNION ALL
        SELECT 'bots', NULL,
               count(*) FILTER (WHERE event_type = 'page_view'),
               count(*) FILTER (WHERE event_type = 'block_click')
        FROM scoped WHERE is_bot
        UNION ALL
""" + _BUCKET_ROWS + """
    )
    SELECT *, NULL::integer AS entity_id, NULL::text AS block_type,
              NULL::text AS title, NULL::boolean AS is_visible
    FROM report_rows
    UNION ALL
    SELECT 'profile', CAST(username AS text), 0, 0, id, NULL, NULL, NULL
    FROM owned_profile
    UNION ALL
    (SELECT 'block', NULL, 0, COALESCE(c.clicks, 0), b.id, b.type, b.title, b.is_visible
     FROM bio_blocks b JOIN owned_profile p ON p.id = b.profile_id
     LEFT JOIN block_counts c ON c.block_id = b.id
     ORDER BY COALESCE(c.clicks, 0) DESC, b.id LIMIT :block_limit)
""")


def _percent(numerator: int, denominator: int) -> float | None:
    return round(numerator * 100 / denominator, 2) if denominator else None


def bio_report(
    db: Session,
    owner_id: UUID,
    dates: tuple[date, date, datetime, datetime],
    include_bots: bool,
) -> BioAnalyticsOut:
    start, end, utc_start, utc_end = dates
    rows = db.execute(_BIO_SQL, {
        "owner_id": owner_id, "start": utc_start, "end": utc_end,
        "include_bots": include_bots, "block_limit": MAX_BLOCKS,
    }).all()

    daily = {
        start + timedelta(days=offset): {"page_views": 0, "block_clicks": 0}
        for offset in range((end - start).days + 1)
    }
    bucket_rows: dict[str, list[dict]] = {key: [] for key in _DIMENSIONS}
    profile_id = username = None
    bot_views = bot_clicks = 0
    blocks = []
    for kind, label, views, clicks, entity_id, block_type, title, visible in rows:
        if kind == "daily":
            daily[date.fromisoformat(label)] = {"page_views": views, "block_clicks": clicks}
        elif kind == "profile":
            profile_id, username = entity_id, label
        elif kind == "bots":
            bot_views, bot_clicks = views, clicks
        elif kind == "block":
            blocks.append((entity_id, block_type, title, visible, clicks))
        elif kind in bucket_rows:
            bucket_rows[kind].append({"label": label, "views": views})

    page_views = sum(day["page_views"] for day in daily.values())
    block_clicks = sum(day["block_clicks"] for day in daily.values())

    def breakdown(kind: str, key: str) -> list[dict]:
        entries = bucket_rows[kind]
        entries.sort(key=lambda row: (-row["views"], row["label"] or ""))
        remainder = page_views - sum(row["views"] for row in entries)
        if remainder:
            entries.append({"label": "Other", "views": remainder, "is_other": True})
        return [
            {key: row["label"], "views": row["views"], "is_other": row.get("is_other", False)}
            for row in entries
        ]

    block_rows = [
        BioBlockAnalyticsOut(id=id_, type=type_, title=title, is_visible=visible,
                             clicks=clicks, ctr=_percent(clicks, page_views),
                             share_percent=_percent(clicks, block_clicks) or 0)
        for id_, type_, title, visible, clicks in sorted(blocks, key=lambda row: (-row[4], row[0]))
    ]
    return BioAnalyticsOut(
        profile_id=profile_id, username=username,
        range={"from": start, "to": end, "timezone": "Asia/Kolkata"},
        include_bots=include_bots, page_views=page_views, block_clicks=block_clicks,
        engagement_rate=_percent(block_clicks, page_views),
        known_bot_views=bot_views, known_bot_block_clicks=bot_clicks,
        bot_views_excluded=0 if include_bots else bot_views,
        bot_block_clicks_excluded=0 if include_bots else bot_clicks,
        daily=[{"date": day, **counts} for day, counts in daily.items()],
        referrers=breakdown("referrers", "host"), source_apps=breakdown("source_apps", "app"),
        devices={name: breakdown(name, "label") for name in ("device_type", "os")},
        countries=breakdown("countries", "country"),
        blocks=block_rows, top_blocks=[row for row in block_rows if row.clicks > 0][:TOP_LIMIT],
        unattributed_block_clicks=block_clicks - sum(row.clicks for row in block_rows),
        definitions={
            "page_views": "Recorded bio page-view events, not unique people.",
            "block_clicks": "Recorded bio block-click events, including retained clicks without a current block; distinct from smart-link clicks.",
            "engagement_rate": "Block clicks divided by page views, in percent; may exceed 100% and is null when views are zero. Not a unique-visitor conversion rate.",
            "ctr": "Per-block recorded clicks divided by all recorded page views in the range, in percent; null when views are zero.",
            "share_percent": "Block clicks divided by all recorded block clicks, including unattributed clicks; zero when no block clicks.",
            "traffic": "Referrers, source apps, devices and countries describe page views only. Browser data is not recorded for bio events. Country is approximate.",
            "blocks": "Current blocks (up to 50), including hidden and zero-click blocks; current title/type/visibility, sorted by clicks then ID.",
            "top_blocks": "Up to 20 current blocks with positive click counts, ordered by clicks then ID.",
            "unattributed_block_clicks": "Recorded clicks not attributable to a current returned block, e.g. deleted blocks whose ID was cleared; included in totals.",
            "known_bots": "Known bot views and clicks are counted separately, regardless of inclusion; excluded by default.",
            "scope": "The caller's owned page, including retained history if now draft. Unclaimed profile returns zero counts and null profile_id/username.",
            "range": "Inclusive Asia/Kolkata calendar dates; UTC storage; recent data may be incomplete.",
        },
    )
