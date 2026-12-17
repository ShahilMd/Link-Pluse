# Backend slice review — 2026-12-05

Reviewed the versioned backend at main (cb04fec), React dashboard at
main (2da7dad), and the most recent tracked docs at 36ea660. The original
docs directory was removed from Git by b416904 and is ignored; this tracked
status note supplements the recovered API_SPEC, ANALYTICS_SPEC, PRD and
IMPLEMENTATION_PLAN_V2 rather than replacing them. AN-02b also reads the current local React workspace at
`/home/shahil/Coding/linkpluse_web` (OverviewPage, AnalyticsPage and analytics-model).

## Latest checkpoint

AN-03 campaign CSV backend endpoints are implemented for a single campaign
and all owned campaigns. The guarded PostgreSQL suite passed 429 tests,
including report parity, bot filtering, formula escaping, and ownership.
The dashboard download integration and AN-04 event retention remain open.

## Dashboard/API coverage

"Present" means routes exist in source and relevant tests exist, not a public
launch sign-off. The React dashboard currently uses local drafts or illustrative
analytics; the browser-to-resource API bridge still needs integration.

| UI surface | API coverage | Remaining |
| --- | --- | --- |
| Account/settings | Account mirror: GET /api/v1/links/me; Better Auth session bridge | Persistent preferences, account deletion/export, billing automation (deferred) |
| Smart links | POST/GET /api/v1/links; GET/PATCH/DELETE /api/v1/links/{id}; activate/deactivate; custom alias at creation; OG and app-routing configuration | UI integration, actual short URL copying; alias immutable after creation; server-side routing/sort filters if needed for paginated UI; quota/rate-limit gates |
| Bio page | Profile GET/PUT, username availability, block CRUD/reorder, theme registry, public page read and beacons | Integrate editor; public React rendering/publishing journey; theme schema cross-repo contract |
| Campaigns | Create/list/rename/delete, assignment via link create/PATCH; single/all-campaign reports (AN-02c, live SQL smoke passed) | CSV; integrate management UI |
| Analytics | Per-link report (AN-02a); all-links report (AN-02b, live SQL smoke passed); event model and private ownership | Campaign report included in AN-02c (live SQL smoke passed); bio analytics AN-02d (live SQL smoke passed); CSV, retention; live UI bridge |
| Overview | AN-02b: inventory, 30-day counts and bio views, today/yesterday, seven-day series and top 3 links (live SQL smoke passed) | Live UI bridge; load verification |

Device verification remains a manual launch gate; app routing is an attempt,
not a guarantee. Billing/QR/custom domains are post-launch tasks in the recovered
implementation plan. Account-wide settings and exports are not connected.

## Slice AN-02a — private per-link report

FR-09, NFR-04, TASK-AN-02 (partial). No schema migration or redirect hot-path
changes. Extend the already authenticated endpoint:

```http
GET /api/v1/links/42/analytics?from=2026-12-01&to=2026-12-05&include_bots=false
Authorization: Bearer <resource JWT>
```

- Preserve short_code, original_url, created_at and total_clicks fields.
- Without dates, use the last 30 local calendar days including today.
- Both dates must be supplied together; inclusive span 1–92 days; 422 otherwise.
  Storage is UTC; report boundaries are Asia/Kolkata midnight and half-open.
- Exclude known bots by default, optionally include them. Headline counts
  exclude interstitial tap and fallback signals in either mode.
- Return range, include_bots, known_bot_clicks, bot_clicks_excluded, zero-filled
  daily rows (date, clicks, app_routing_attempts), referrers, source_apps,
  devices (device_type/os/browser), countries, deep_link and definitions.
- Each breakdown returns at most 20 known categories, null (unknown) and an
  Other bucket if needed (is_other=true); each dimension sums to total clicks.
- deep_link includes eligible, android_intent, ios_interstitial, interstitial_tap,
  web_fallback, direct_web_redirects, and success_estimate (0–100 percent or
  null without eligible events). The estimate is uncorrelated and does not
  prove app opens. Non-bot action=none counts are reported as direct web redirects.
- Valid owners only; unknown/cross-owner link returns 404. SQL parameters never
  interpolate request data. SET LOCAL statement_timeout = 5s protects reporting;
  DB errors return generic 503 after rollback. The report aggregates from one
  PostgreSQL statement snapshot, so daily totals and breakdowns agree.
- Definition text accompanies values; destination edits can retain prior history.
  90-day automated retention and analytics-specific rate limits are not yet
  implemented and must not be advertised as enforced.

## AN-02a evidence (previous session)

Installed locked Python dependencies with uv. Tested against a fresh disposable
PostgreSQL 16.2 database on 127.0.0.1:5433/linkpulse_test using the existing test
guard and migrations. No live database or authentication tables touched.

- Focused suite: 47 passed (new report, existing analytics, authorization and
  deep-link redirect).
- Full suite: 350 passed, 2 failed. Both pre-existing theme schema checks look
  for web/src/lib/theme.schema.json, removed from this repository with the old
  Next.js frontend. Not changed as part of this slice.
- No schema changes. No claim of load/capacity verification.

## Slice AN-02b — all smart links and overview

FR-09, NFR-04, TASK-AN-02 (partial). **Implemented; live PostgreSQL SQL smoke verified; guarded integration
gate pending.** Reuses the AN-02a metric definitions and aggregation from
`app/analytics.py`. No migration, ingestion, redirect or frontend changes.

```http
GET /api/v1/analytics/links?from=2026-12-01&to=2026-12-05&include_bots=false
GET /api/v1/analytics/overview
Authorization: Bearer <resource JWT>
```

- All-links returns the shared smart-link report fields (range, bot counts,
  totals, daily, breakdowns, deep-link funnel and definitions), with
  `top_links: [{id, short_code, title, clicks}]` (up to 20 clicked links).
  It omits the single-link metadata fields. Rank by clicks descending then ID
  ascending, even for duplicate titles. Zero-click links are absent from rankings.
- The scope is the caller's current active and disabled links, excluding
  soft-deleted links and ownerless legacy rows. Disabled links retain history.
  The existing per-link report contract remains unchanged.
- Overview has a fixed 30-day range including today with known bots excluded:
  `total_links`, `active_links`, `disabled_links`, `total_clicks`,
  `bio_page_views`, `today_clicks`, `yesterday_clicks`, seven daily rows,
  top three links (30-day rankings), deep-link funnel/estimate, known bot
  click counts, and metric definitions. Inventory is current, not date-filtered.
- Bio views are recorded non-bot page_view events over the same 30-day
  window for the owner's profile (including retained history if now draft).
  Block clicks are not page views and are not smart-link clicks. No profile
  yields zero. Full bio reporting stays in its own slice.
- Date boundary, bot exclusion, funnel exclusions, top-N/Other and 5s local
  SQL timeout semantics are unchanged. Aggregates and ranking metadata come
  from one SQL statement snapshot; all request values are bound parameters.
  DB failures roll back and return the existing generic 503 detail response.
- The React all-smart-links analytics filters and rankings, and home
  inventory/click/view cards can consume these contracts when the server-side
  resource bridge is connected. No demo values were wired into live metrics.

### AN-02b evidence — 2026-12-05

- 11 new database-independent checks passed: response mapping, shared
  per-link schema compatibility, overview range/series, SQL bind names,
  OpenAPI routes, 422 validation and timeout/rollback handling.
- 127 passed across those checks plus existing validation, classifier,
  device detection and short-code tests. One pre-existing duplicate
  redirect operation ID OpenAPI warning.
- 13 PostgreSQL integration cases added (`tests/test_analytics_overview.py`):
  account and lifecycle scope, aggregate consistency, bounded rankings,
  midnight boundaries, bio view isolation, empty state, invalid filters,
  auth requirements and real SQL failure recovery. They are **not verified**.
- Both the existing per-link integration suite and the new overview suite
  stop at fixture setup: the execution sandbox denies loopback sockets and
  Docker socket access. No guarded DB connection was established; no migration
  or database data was changed. The earlier AN-02a evidence is not a fresh
  test run. Run the following on the developer machine with the guarded DB:

```bash
docker compose up -d db-test
uv run pytest -q tests/test_analytics_query_unit.py tests/test_analytics_overview.py tests/test_analytics_report.py tests/test_analytics.py tests/test_auth.py
uv run pytest
```

Do not advance the verified slice gate until the database tests pass.
Shahil authorized continuing implementation to AN-02c while this gate is pending.

## Slice AN-02c — campaign analytics

FR-07/09/10, NFR-04, TASK-AN-02 (partial). **Implemented; live PostgreSQL SQL smoke verified; guarded integration
gate pending.** The actual React AnalyticsPage offers both
selected campaign and All campaigns, so both scopes have a resource endpoint.

```http
GET /api/v1/campaigns/42/report?from=2026-12-01&to=2026-12-05&include_bots=false
GET /api/v1/campaigns/report?from=2026-12-01&to=2026-12-05
Authorization: Bearer <resource JWT>
```

- Both return the shared smart-link analytics (daily, breakdowns, bot
  counts, deep-link funnel/estimate, definitions) and top 20 positive-click
  rankings, using the same filters and date boundaries as AN-02a/b.
- The query checks both link ownership and campaign ownership. Missing,
  deleted or another owner's campaign returns the same 404 for the single
  report. All campaigns excludes ungrouped, ownerless and deleted links;
  disabled links retain history.
- FR-07 current-membership attribution: a reassigned link's retained events
  follow its current campaign irrespective of the event's campaign_id.
  A removed campaign ungroups its links without erasing their link history.
  This limitation is explicitly included in the definitions.
- `campaign_id` and `campaign_name` identify the selected campaign (both
  null when all campaigns are selected); `total_links` is current inventory.
  `links` contains {id, short_code, title, campaign_id, clicks}, including
  zero-click members, in ascending ID order. `after_id` defaults to 0,
  `limit` defaults to 25 (1–100), and `next_after_id` is null on the last
  page. Pagination changes neither aggregate totals nor the top 20.
  Explicit numeric ID keyset pagination is used because the stable member
  ID is already included in the report; no global pagination change.
- One statement snapshot contains campaign metadata, totals, member inventory,
  table page and rankings. Bound SQL parameters, 5s statement timeout,
  generic 503 and rollback match the prior analytics endpoints. No schema,
  ingestion, redirect or frontend changes. CSV is AN-03.

### AN-02c evidence — 2026-12-05

- Six new database-independent tests passed (mapping, bound parameters,
  pagination, 404, all-campaign empty report, route registration, timeout and
  rollback). 133 passed across the new tests and the AN-02b regression selection;
  one existing duplicate redirect operation ID warning.
- 14 PostgreSQL integration cases collected (`tests/test_campaign_analytics.py`):
  current membership after reassignment/deletion, multiple groups, owner
  isolation even with inconsistent membership, zero/daily/bucket consistency,
  bot toggle, pagination/rank caps, invalid inputs, auth and SQL error rollback.
  The focused suite was attempted; it stopped before the first test at
  guarded DB fixture setup (psycopg OperationalError). No execution evidence
  for those cases or live capacity. AN-02b remains pending PostgreSQL checks.
- Verify both slices on the guarded test DB:

```bash
docker compose up -d db-test
uv run pytest -q tests/test_campaign_analytics_unit.py tests/test_campaign_analytics.py tests/test_campaigns.py tests/test_analytics_query_unit.py tests/test_analytics_overview.py tests/test_analytics_report.py
uv run pytest
```

Next AN-02d: bio reporting. After reports: AN-03 CSV, AN-04 retention.
Connect the React UI through its server-side auth bridge, never browser
storage for resource JWTs. No slice gate is signed off without DB evidence.

## AN-02b/c verification retry — 2026-12-05

Shahil requested testing against the configured live development database.
The destructive pytest fixture remains guarded: it drops resource tables and
the Alembic version table and must never be redirected to a shared database.

- Fresh focused run: 17 database-independent tests passed; all 27 integration
  cases errored at guarded PostgreSQL fixture setup, not at report assertions.
- Docker socket access and loopback sockets are denied in this execution
  session. A read-only connection to the configured live database also failed
  with a DNS/network-related OperationalError. No database was changed.
- A full pytest attempt was interrupted after the repeated setup failures and
  a stalled auth test; it is not a completed regression run.
- Added `scripts/verify_live_analytics.py`: opt-in read-only PostgreSQL smoke
  check for all-links, overview, all-campaigns and selected campaign using
  existing data (no fixture inserts, schema changes, or auth sync).
  Independently compares counts, daily totals, dimensions, top rankings,
  member pagination, bot filters, bio views, and a foreign campaign rejection.
  The script uses a repeatable-read, read-only transaction with a five-second
  statement timeout; no database credentials or account IDs are printed.
  The live attempt was blocked by the same connection failure. Empty or absent
  samples do not prove nonempty-data behavior. It calls route functions
  internally, so the separate JWT/HTTP/fixture tests remain required.

Run from the repository root on a machine with database connectivity:

```bash
# Existing configured live database — read-only; no reset.
uv run python -m scripts.verify_live_analytics

# Complete deterministic integration suite — guarded test database only.
docker compose up -d db-test
uv run pytest -q tests/test_analytics_query_unit.py tests/test_analytics_overview.py tests/test_campaign_analytics_unit.py tests/test_campaign_analytics.py
```

AN-02b/c verification remains pending until the real database checks pass.

### Live verifier diagnostics follow-up

Shahil's local run reached a PostgreSQL ProgrammingError. The original
verifier only printed the exception class, so the precise cause is unknown.
The verifier now runs read-only schema preflight checks (including the
expected resource Alembic head 20261204_06), prints each check stage, and
extracts the underlying SQLSTATE even if a route wraps the SQL error in
HTTP 503. It does not print connection strings, SQL parameters, or user data.
If the schema is incomplete, it reports the exact required table/column names
and stops before running analytics queries. No migration is applied by the
verifier. Three diagnostic unit tests passed; 20 analytics/diagnostic unit
tests passed in total. Real DB verification still requires the local result.

Local diagnostic result supplied by Shahil: database revision is
`20261123_05`, while the repository head is `20261204_06`. The missing
`campaigns` table and lifecycle/campaign columns confirm the schema mismatch.
The existing upgrade revision adds the table, columns, constraints and indexes;
it does not drop existing resource rows. Apply the upgrade only to the intended
development database after confirming the configured target and taking a backup.
Then rerun the read-only verifier. No migration has been run by the agent and
AN-02b/c remain unverified against live data.

### Live database empty-state verification

Shahil applied the existing migration and ran the read-only verifier locally.
Confirmed: PostgreSQL reachable, live Alembic head `20261204_06`, required
tables/columns present. Real SQL passed all-links, overview and all-campaigns
with both bot filters on an empty scope. The configured DB has no existing
owned links/campaigns; populated reports, selected campaign and cross-owner
assertions were skipped, not verified.

Added the optional `scripts/verify_live_analytics_fixtures.py` development
smoke check. It creates five session-local temporary tables with column
types from the migrated resource tables (`WITH NO DATA`), verifies that
unqualified report SQL resolves to those temporary tables, and inserts
synthetic fixtures explicitly into `pg_temp` only. No application rows,
defaults, sequences, auth tables or persistent schema changes are involved;
the entire transaction is rolled back. The fixture checks known nonzero
totals, date boundaries, bots, Other buckets, funnel, current membership,
disabled/deleted links, zero-click pagination, bio views and inaccessible
campaigns. It does not replace the guarded HTTP/auth/constraint test suite.

```bash
uv run python -m scripts.verify_live_analytics_fixtures
```

Three new safety/fixture unit cases passed; the focused verifier and
analytics unit run now totals 23 passed. The agent's live connection is
still blocked by OperationalError. Populated SQL evidence is pending
Shahil's local run; the full guarded integration gate remains pending.


### Live populated-fixture verification — passed

Shahil's local run of `uv run python -m scripts.verify_live_analytics_fixtures`
completed successfully against the migrated PostgreSQL database (23 seconds).
All reported assertions passed: all-links, overview, all-campaigns and
selected campaign with both bot filters; known fixture totals, date bounds,
funnel estimates, lifecycle scope, current membership, zero-click member
pagination, rankings and tenant isolation. The temporary transaction rolled
back successfully; no permanent application data was written.

**Current gate:** AN-02b and AN-02c are implemented and verified at the live
PostgreSQL report-query level on empty and deterministic populated scopes.
The 23 unit checks also passed. This is not a complete guarded integration
suite run: the 27 HTTP/auth/fixture cases still require a reachable guarded
database. No production/load verification is claimed. Next implementation
slice: AN-02d (bio analytics).


## Slice AN-02d — bio page analytics

**Implemented; populated live PostgreSQL report SQL verified; guarded integration pending.** The dashboard's
bio analytics tab can consume the owner-authenticated endpoint below.

```http
GET /api/v1/bio/analytics?from=2026-12-01&to=2026-12-05&include_bots=false
Authorization: Bearer <resource JWT>
```

- Uses the same inclusive local dates, 1–92 day limit, 30-day default,
  Asia/Kolkata half-open UTC boundaries, bot filter and 5s SQL timeout as the
  smart-link reports. One statement snapshot; request values are bound.
- Returns profile_id/username, page_views, block_clicks, engagement_rate,
  known/excluded bot view and click counts, zero-filled daily rows,
  source apps, referrers, device type/OS, countries, current blocks,
  top_blocks, unattributed_block_clicks and definitions.
- Traffic buckets count views, not block clicks (top 20 known + unknown +
  Other). No bio browser data is recorded. Bio and smart-link counts are
  distinct event streams.
- Engagement and per-block CTR = clicks/views ×100, not conversion of
  unique people; may exceed 100%; null when views=0. Per-block share uses
  all block clicks as denominator, zero if no clicks.
- Current blocks include hidden and zero-click blocks (max 50); top_blocks
  is up to 20 positive-click blocks. Both ordered by clicks descending,
  then ID. Retained deleted/missing or inconsistent foreign-block events
  still count in totals and are reported as unattributed, with no foreign
  block metadata leaked.
- Profile ownership is resolved inside the report statement, including draft
  history. No profile yields HTTP 200, null profile metadata and zero-filled
  series so the UI can distinguish unclaimed vs claimed with no traffic.
  DB errors return generic 503 after rollback, as prior reporting routes.
- No schema migration, redirect/ingestion or frontend changes.

### AN-02d verification

- 5 new database-independent cases; 144 passed across the regression
  selection (28 analytics/verifier unit cases plus 116 existing unit tests).
  Existing duplicate redirect-operation OpenAPI warning persists.
- 10 guarded PostgreSQL integration cases collected; the attempted run stopped
  at DB connection setup, before assertions. The live fixture attempt also
  failed to connect in this execution environment.
- Both local verification scripts now include bio analytics. The temporary
  fixture script creates six session-local resource tables and adds deterministic
  bio events/blocks. It asserts the 2 views/5 clicks/250% engagement case,
  owner isolation, unknown/deleted blocks, bot toggle, top-N and empty states;
  all writes are explicitly temporary and the transaction is rolled back.
- Run on the development machine with database access:

```bash
uv run python -m scripts.verify_live_analytics_fixtures
```

Guarded HTTP/auth suite and live SQL assertions for AN-02d remain unverified.
Next implementation slice: AN-03 CSV export, after the new SQL smoke evidence.


### AN-02d live populated-fixture verification — passed

Shahil ran `uv run python -m scripts.verify_live_analytics_fixtures` against
the configured migrated development PostgreSQL database (27 seconds).
The output confirms that AN-02b/c regression smoke checks and AN-02d's
populated assertions all passed with both bot filters. Verified bio views,
block clicks, CTR/engagement, deleted/hidden block attribution, bounded
buckets/rankings and owner isolation. The temporary fixture transaction
rolled back successfully, with no permanent application rows written.

AN-02d is verified at the real PostgreSQL report-query level. The 10 guarded
HTTP/auth integration cases for this slice (and earlier outstanding
integration cases) are still pending a reachable guarded database; no load
or production sign-off is implied. AN-02 query-layer implementation is
complete. Next slice: AN-03 CSV export.
