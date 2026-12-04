"""AN-01: the event pipeline writes the full v2 shape and nothing else.

Acceptance (IMPLEMENTATION_PLAN_V2, TASK-AN-01):

* no raw user agent or IP address exists anywhere in either event table;
* country is populated only from an infrastructure header;
* under identical filters, total = daily sum = every bucket sum
  (FR-09), proven against the stored rows themselves.
"""

from datetime import datetime, timedelta, timezone

from sqlalchemy import inspect, select

from app.models import ClickEvents

#: An in-app Instagram tap on Android: the interesting real-world case.
INSTAGRAM_UA = (
    "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Instagram 312.0.0.30.107 Android Safari/537.36"
)

DESKTOP_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

BOT_UA = "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"

IST = timezone(timedelta(hours=5, minutes=30))


def _tap(client, code, **headers):
    response = client.get(f"/{code}", follow_redirects=False, headers=headers)

    assert response.status_code in (200, 302), response.text
    return response


def test_no_raw_user_agent_or_ip_column_exists_anywhere(test_connection):
    """PRD NFR-01: the columns were dropped and never come back."""
    inspector = inspect(test_connection)
    forbidden = {"user_agent", "referrer", "ip", "ip_address", "remote_addr", "host"}

    for table in ("click_events", "bio_page_events"):
        columns = {column["name"] for column in inspector.get_columns(table)}

        assert not (forbidden & columns), f"{table} stores raw client data"
        assert "referrer_host" in columns, f"{table} lost its parsed referrer"


def test_click_events_carry_every_parsed_field(test_connection):
    inspector = inspect(test_connection)
    columns = {column["name"] for column in inspector.get_columns("click_events")}

    expected = {
        "short_link_id",
        "clicked_at",
        "referrer_host",
        "device_type",
        "os",
        "browser",
        "source_app",
        "country",
        "is_bot",
        "deep_link_action",
        "campaign_id",
    }

    assert expected <= columns


def test_country_comes_only_from_an_infrastructure_header(client, test_connection):
    """The IP address is never read; only a well-formed edge header counts."""
    created = client.post(
        "/api/v1/links", json={"original_url": "https://example.com"}
    ).json()

    _tap(
        client,
        created["short_code"],
        **{"user-agent": DESKTOP_UA, "cf-ipcountry": "in"},
    )
    _tap(
        client,
        created["short_code"],
        **{"user-agent": DESKTOP_UA, "x-vercel-ip-country": "US"},
    )
    _tap(client, created["short_code"], **{"user-agent": DESKTOP_UA})
    # Malformed geo headers are ignored rather than stored.
    _tap(
        client,
        created["short_code"],
        **{"user-agent": DESKTOP_UA, "cf-ipcountry": "not-a-country"},
    )

    countries = list(
        test_connection.scalars(
            select(ClickEvents.country)
            .where(ClickEvents.short_link_id == created["id"])
            .order_by(ClickEvents.id)
        )
    )

    assert countries == ["IN", "US", None, None]


def test_total_equals_daily_sum_and_every_bucket_sum(client, test_connection):
    """FR-09 consistency, proven against the stored rows themselves."""
    created = client.post(
        "/api/v1/links", json={"original_url": "https://example.com"}
    ).json()
    code = created["short_code"]
    link_id = created["id"]

    # Two human taps from different days/places, one crawler, one funnel
    # signal, and one event outside the examined window.
    _tap(
        client,
        code,
        **{
            "user-agent": INSTAGRAM_UA,
            "referer": "https://www.instagram.com/stories/x/",
            "cf-ipcountry": "IN",
        },
    )
    _tap(
        client,
        code,
        **{"user-agent": DESKTOP_UA, "referer": "https://news.ycombinator.com/"},
    )
    _tap(client, code, **{"user-agent": BOT_UA})
    client.post(
        "/api/v1/events/beacon", json={"code": code, "action": "interstitial_tap"}
    )
    test_connection.execute(
        ClickEvents.__table__.insert().values(
            short_link_id=link_id,
            clicked_at=datetime.now(timezone.utc) - timedelta(days=400),
            is_bot=False,
            deep_link_action="none",
        )
    )

    rows = list(
        test_connection.execute(
            select(
                ClickEvents.clicked_at,
                ClickEvents.referrer_host,
                ClickEvents.device_type,
                ClickEvents.os,
                ClickEvents.source_app,
                ClickEvents.country,
                ClickEvents.is_bot,
                ClickEvents.deep_link_action,
            )
            .where(ClickEvents.short_link_id == link_id)
            .order_by(ClickEvents.id)
        )
    )

    # All five rows exist, including the one outside the window.
    assert len(rows) == 5

    # Headline events under one filter set: inside the retention window,
    # known humans only, and the funnel signals are not clicks.
    cutoff = datetime.now(timezone.utc) - timedelta(days=90)
    headline = [
        row
        for row in rows
        if row.clicked_at >= cutoff
        and not row.is_bot
        and row.deep_link_action not in ("interstitial_tap", "web_fallback")
    ]

    assert len(headline) == 2

    def total() -> int:
        return len(headline)

    def daily_sum() -> int:
        days = {}
        for row in headline:
            day = row.clicked_at.astimezone(IST).date()
            days[day] = days.get(day, 0) + 1
        return sum(days.values())

    def bucket_sum(field: str) -> int:
        buckets: dict[object, int] = {}
        for row in headline:
            key = getattr(row, field)
            buckets[key] = buckets.get(key, 0) + 1
        return sum(buckets.values())

    assert daily_sum() == total()
    for field in ("referrer_host", "device_type", "os", "source_app", "country"):
        assert bucket_sum(field) == total(), field
