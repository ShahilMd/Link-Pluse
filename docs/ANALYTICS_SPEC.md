# LinkPulse — Analytics Specification (P3)

**Version:** 1.0 · **Date:** November 22, 2026 · **Status:** Design for implementation. Extends PRD FR-08/09/10 and NFR-04; all honesty/labeling rules from PRD v1.1 still apply.

Related: [Deep linking engine](DEEP_LINKING_ENGINE.md), [Bio pages](BIO_PAGES.md), [Database schema](DATABASE_SCHEMA.md).

---

## 1. Metrics philosophy (non-negotiable)

- We report **recorded requests**, never unique humans, sales, or ROI.
- Bots, preview crawlers, repeat taps, and prefetch may be recorded; headline metrics exclude known bots, and this is labeled.
- Deep-link success is an **estimate** derived from interstitial beacons, labeled as such.
- Every chart and export carries a one-line definition of what the number means.

## 2. Event model

### 2.1 `click_events` (smart links) — extends existing table

| Field | Source | Notes |
| --- | --- | --- |
| `id`, `short_link_id`, `clicked_at` (UTC) | server | existing |
| `referrer_host` | parsed `Referer` | hostname only; path/query stripped; invalid → `null` ("Direct/Unknown" in UI) |
| `device_type` | UA parse | `mobile / tablet / desktop / bot` |
| `os` | UA parse | `ios / android / windows / macos / linux / other` |
| `browser` | UA parse | family only: `chrome / safari / firefox / webview / other` |
| `source_app` | UA parse | `instagram / facebook / tiktok / x / snapchat / linkedin / null` — the app the tap came **from** |
| `country` | edge/CDN geo header (e.g. `CF-IPCountry`, `X-Vercel-IP-Country`) | ISO-2; **IP itself is never read or stored**; `null` when no header |
| `is_bot` | UA classify | excluded from headline metrics, visible in "bot traffic" note |
| `deep_link_action` | redirect pipeline | `none / android_intent / ios_interstitial / interstitial_tap / web_fallback` |
| `campaign_id` (denormalized) | link at click time | recorded snapshot for the deferred historical-attribution review (D-06); **MVP campaign reports group by the link's current membership** (FR-07), explicitly labeled |

**Funnel actions are not clicks.** `interstitial_tap` and `web_fallback` describe what happened *after* the interstitial was shown. They are stored as events so the deep link funnel can be measured, but they are excluded from the click count a creator sees, otherwise every iOS tap would be counted twice. A click is an event whose action is `none`, `android_intent` or `ios_interstitial`.

### 2.2 `bio_page_events` (bio pages)
`id, bio_profile_id, occurred_at (UTC), event_type (page_view | block_click), block_id (nullable), referrer_host, device_type, os, source_app, country, is_bot`

### 2.3 Beacon events

`interstitial_tap` and `web_fallback` arrive via `POST /api/v1/events/beacon` (§9 of DEEP_LINKING_ENGINE.md) and are stored as click_events with the matching `deep_link_action`. Beacon rows carry no referrer/geo enrichment beyond what's in the request line.

## 3. Aggregations (all computed on read in v2 — no aggregate tables)

| View | Query | Notes |
| --- | --- | --- |
| Totals | count by link/page over range | exclude `is_bot` by default (toggle: "include bots") |
| Daily series | count grouped by Asia/Kolkata day, zero-filled | half-open UTC intervals per NFR-04 |
| Referrers | top 20 `referrer_host` + Other + Unknown | |
| Devices | device_type, os, browser breakdowns | three separate donut tables |
| Source apps | top `source_app` + Direct/Unknown | **creator's most-loved chart** |
| Countries | top 20 ISO-2 | coarse, labeled "approximate" |
| Deep-link funnel | counts by `deep_link_action` | success estimate = `android_intent + ios_interstitial − web_fallback` over eligible taps |
| Bio page | views, clicks per block, CTR per block, views→click rate | |

Consistency rule (PRD FR-09): under identical filters, total = daily sum = sum of referrer buckets = sum of device buckets. Fixture tests must prove this.

## 4. Dashboard views

1. **Overview home:** current active/disabled link inventory; recorded smart-link clicks and non-bot bio page views over the last 30 Asia/Kolkata calendar days (including today); today vs yesterday taps, seven-day sparkline, top 3 clicked links over the 30-day window, deep-link success estimate card. Known bots excluded. Separate view/block-click counts from smart-link clicks.
2. **Link detail / all smart links:** totals, daily series (range picker 7/30/90d), referrers, source apps, devices, countries, deep-link funnel, CSV export button. All-links includes current active/disabled links of the owner, excluding soft-deleted and ownerless links; top 20 clicked links ranked by count then ID. Disabled history stays visible. The existing per-link lookup is unchanged.
3. **Campaign report:** per PRD FR-10 — one campaign or all currently assigned campaigns; same date/bot filters and breakdowns as the smart-link report, top 20 clicked links, paginated per-link table including zero-click members, and CSV (AN-03). Both campaign and link must belong to the caller. Current membership moves retained history with the link; ungrouped/deleted/ownerless links are excluded.
4. **Bio page detail:** separate page views and block clicks series; view-based source/referrer/device/OS/country breakdowns (top 20 known + Unknown/Other), block CTR table (current blocks, including hidden and zero-click, max 50), top 20 clicked blocks. Retained clicks with deleted/missing block IDs count as unattributed; no foreign block details. Views→click rate and per-block CTR are recorded clicks divided by page views, can exceed 100%, and are null when there are no views. Unclaimed page has null metadata and zero-filled counts; retained draft history remains accessible to owner. No browser dimension for bio events.
5. All ranges default to last 30 days; 90-day hard cap on free tier display, data retention per plan (PRD NFR-01: 90 days events).

## 5. CSV export

- Same filters as the UI; columns: date, link/page, total clicks, unique referrer hosts, top source app, deep-link success estimate.
- Header comment rows state: timezone (Asia/Kolkata), generated-at, metric definitions, bot exclusion, retention caveat, campaign current-membership caveat (FR-10).
- Formula-injection protection: prefix cells starting with `= + - @` with `'`.

## 6. Retention & privacy

- Events retained 90 days (rolling delete job, PRD NFR-01). UI labels totals as "last 90 days" when applicable.
- No raw UA, no IPs, no cookies on the redirect or bio page. Geo comes only from infrastructure headers.
- Account deletion cascades: links → click_events, profile → bio_page_events; code tombstones keep only the code string and retirement date.

## 7. Performance rules

- Indexes: `(short_link_id, clicked_at)`, `(bio_profile_id, occurred_at)`, plain `(clicked_at)` / `(occurred_at)` for the retention job (a static partial index cannot use `now()`, so a plain index is used — recorded in DECISIONS.md).
- All dashboard queries bounded: date range ≤ 92 days, breakdowns top-N with `LIMIT 21`, statement timeout 5s for analytics routes (separate from redirect path budget).
- If event volume outgrows on-read aggregation (>5M rows/link in retention window — unlikely at launch envelope), the upgrade path is a nightly roll-up table — a recorded future decision, not v2 scope.
