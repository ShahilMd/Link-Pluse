# LinkPulse — API Specification v2

**Version:** 1.0 · **Date:** November 22, 2026 · **Status:** Contract design. Document exact status codes and payload bounds in FastAPI schemas as each endpoint is implemented (PRD §7 note).

Base: `https://api.linkpulse.example/api/v1` (placeholder until domain decision). Auth: session cookie (`__Host-` prefix, HttpOnly, SameSite=Lax, Secure) for the dashboard. All JSON. All times UTC ISO-8601.

## 1. Conventions

- **Errors:** `{"error": {"code": "alias_taken", "message": "…", "details": {...}}}` with correct HTTP status. 4xx = client problem, 5xx = ours.
- **Pagination:** `?cursor=<opaque>&limit=<1..100>` (default 25) → `{"items": [...], "next_cursor": null|string}`.
- **Rate limits:** per FR-12; responses include `Retry-After` on 429. Public endpoints limit by IP bucket, authenticated by account.
- **Idempotency:** POSTs accept `Idempotency-Key` header (24h dedupe) on create endpoints.
- **Owner scoping:** every resource route checks ownership (FR-02); cross-owner access returns 404 (non-disclosing).

## 2. Auth (`/api/auth/*`, served by the web app)

Identity is not a FastAPI concern (D-22). Better Auth, running inside the Next.js app, owns credentials, sessions, verification, recovery and the JWT the resource API verifies. The paths below are the library's; the browser reaches them through `authClient`, and FastAPI never sees a password, a session cookie or a verification token.

| Method | Path | Body → Response | Notes |
| --- | --- | --- | --- |
| POST | `/api/auth/sign-up/email` | `{email, password, name}` → session state + verification email | Non-disclosing for an existing address (FR-01); sign in waits for verification |
| POST | `/api/auth/sign-in/email` | `{email, password}` → session cookie | Throttled by Better Auth's rate limit |
| POST | `/api/auth/sign-in/social` | `{provider: "google", callbackURL, errorCallbackURL?}` → `{url, redirect: true}` | Google only. Registered when `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` are set; PKCE (S256) and `prompt=select_account` |
| GET | `/api/auth/callback/google` | provider redirect → session cookie → `callbackURL` | A failure redirects to `errorCallbackURL?error=<code>` (codes mapped in `web/src/lib/auth-errors.ts`) |
| POST | `/api/auth/sign-out` | → 204 | Revokes the session |
| POST | `/api/auth/send-verification-email` | `{email, callbackURL}` → 200 always | Rate-limited |
| GET | `/api/auth/verify-email?token=` | → redirect to `callbackURL` | Single use |
| POST | `/api/auth/request-password-reset` | `{email, redirectTo}` → 200 always | |
| POST | `/api/auth/reset-password` | `{token, newPassword}` → 200 | Revokes all sessions |
| GET | `/api/auth/get-session` | → session + user, or `null` | |
| GET | `/api/auth/token` | → `{token}` (15 min RS256 JWT) | What the web app forwards to FastAPI |
| GET | `/api/auth/jwks` | → public key set | FastAPI verifies the bearer token against it |

Social sign-in rules: a Google identity that matches an existing password account is linked only when that account has already verified its email (`accountLinking.requireLocalEmailVerified`), so an unverified sign up cannot be taken over. A new Google user arrives verified, because Google asserts the address. `GET /api/v1/me` on the resource API remains the product profile (plan, verification) for both kinds of account.

## 3. Smart links (`/links`)

| Method | Path | Body → Response | Notes |
| --- | --- | --- | --- |
| POST | `/links` | `{original_url, title?, alias?, campaign_id?, deep_link_enabled?, og_*?}` → 201 `LinkOut` | Alias 3–12 `[a-z0-9-]`, lowercase; 409 `alias_taken`; bounded collision retry (FR-04) |
| GET | `/links` | `?q=&campaign_id=&status=&cursor=` → page of `LinkOut` | Owner's only |
| GET | `/links/{id}` | → `LinkOut` | |
| PATCH | `/links/{id}` | `{title?, original_url?, campaign_id?, deep_link_enabled?, og_*?}` → `LinkOut` | Destination edits keep history (disclosed, FR-05) |
| POST | `/links/{id}/deactivate` / `/activate` | → `LinkOut` | Disabled → public generic 404 |
| DELETE | `/links/{id}` | → 204 | Soft delete + tombstone; confirm in UI |

Soft deletion is terminal, including when activation and deletion overlap.
Bio blocks can reference an owned active or disabled link. Public Bio pages
omit disabled links until reactivation and omit deleted targets.

`LinkOut`: `{id, short_code, short_url, original_url, title, campaign_id, status, deep_link_enabled, og_title, og_description, og_image, created_at, updated_at, total_clicks_30d}`

## 4. Campaigns (`/campaigns`)

Standard owner CRUD: `POST /campaigns`, `GET /campaigns`, `PATCH /campaigns/{id}` (rename), `DELETE /campaigns/{id}` (links become ungrouped, FR-07). Body `{name}` ≤80 chars, unique per owner.

Campaign creation accepts optional `add_link_ids`. Patching accepts optional
`add_link_ids` and `remove_link_ids` alongside `name`. Each request applies
the name and all membership changes in one transaction. An addition moves the
link from its current campaign. Removing a link outside the target campaign
returns `409`. Missing, deleted, or foreign links return `404` and the entire
operation rolls back. The combined list accepts up to 10,000 distinct IDs.

## 5. Analytics

| Method | Path | Response | Filters |
| --- | --- | --- | --- |
| GET | `/links/{id}/analytics` | `AnalyticsOut` | `?from=&to=` (≤92 days, Asia/Kolkata calendar) |
| GET | `/campaigns/{id}/report` | `CampaignAnalyticsOut` | same date/bot filters; `after_id`, `limit` |
| GET | `/campaigns/report` | `CampaignAnalyticsOut` for all current campaigns | same |
| GET | `/campaigns/{id}/report.csv` | CSV download | same (FR-10 safety rules) |
| GET | `/campaigns/report.csv` | CSV download for all owned campaigns | same |
| GET | `/analytics/links` | `AllLinksAnalyticsOut` | same per-link date and bot filters |
| GET | `/analytics/overview` | `OverviewAnalyticsOut` | fixed last 30 calendar days, excludes known bots |

`AnalyticsOut`:
```json
{
  "short_code": "abc123", "range": {"from": "…", "to": "…", "timezone": "Asia/Kolkata"},
  "total_clicks": 0, "bot_clicks_excluded": 0,
  "daily": [{"date": "2026-11-22", "clicks": 0}],
  "referrers": [{"host": "instagram.com", "clicks": 0}],
  "source_apps": [{"app": "instagram", "clicks": 0}],
  "devices": {"device_type": [...], "os": [...], "browser": [...]},
  "countries": [{"country": "IN", "clicks": 0}],
  "deep_link": {"eligible": 0, "android_intent": 0, "ios_interstitial": 0,
                "interstitial_tap": 0, "web_fallback": 0, "success_estimate": 0},
  "definitions": {"total_clicks": "Recorded redirect requests, excluding known bots…"}
}
```

Campaign CSV endpoints accept the JSON report's `from`, `to`, and
`include_bots` filters. They include report metadata, one row per local day,
and the current campaign members, including links with zero clicks.
Exports over 1,000 members return 422. A missing or foreign campaign returns 404.
Daily unique referrer hosts exclude unknowns. The top source app is the most
frequent known app, with ties sorted by name. Days with no routing attempts
leave the routing estimate blank.

### AN-02a/b implemented contracts

Both smart-link report endpoints accept inclusive `from`/`to` dates (both or
neither, 1–92 days); omission defaults to the last 30 local calendar days.
`include_bots` is a boolean defaulting to false. Invalid filters return 422.
All endpoints require a valid resource bearer JWT.

The shared report contains `range`, `include_bots`, `total_clicks`,
`known_bot_clicks`, `bot_clicks_excluded`, `daily` (date, clicks and
app_routing_attempts), `referrers`, `source_apps`, `devices`, `countries`,
`deep_link` (including direct_web_redirects and nullable success_estimate),
and `definitions`. Each dimension has a maximum of 20 known categories,
an unknown null bucket and an Other bucket (`is_other=true`). Per-link
reports also have short_code, original_url and created_at.

`GET /analytics/links` uses the same shared report; instead of single-link
metadata it has `top_links: [{id, short_code, title, clicks}]`.
It includes only currently active/disabled links of the caller, excludes
deleted and ownerless links, and returns at most 20 positive-click rankings
ordered by clicks descending then ID ascending.

`GET /analytics/overview` returns:

- `range`: the last 30 Asia/Kolkata calendar days including today.
- `total_links`, `active_links`, `disabled_links`: current owned inventory,
  not date-filtered; deleted and ownerless links excluded.
- `total_clicks`, `known_bot_clicks`, `bot_clicks_excluded`,
  `include_bots=false`: 30-day smart-link counts under the same scope.
- `bio_page_views`: 30-day non-bot recorded page views for the owned profile
  (zero if unclaimed; retained history included for draft profiles).
- `today_clicks`, `yesterday_clicks`, `daily`: local-day counts and the
  seven-day zero-filled sparkline (same daily row schema as the report).
- `top_links`: at most three clicked links over the 30-day range.
- `deep_link`, `definitions`: same 30-day funnel and estimate, with labels
  explaining each overview metric.

A request counts recorded events, not people; the estimate cannot verify app
opens. Each new route uses a single SQL statement snapshot and a 5s
transaction-local statement timeout, rolling back and returning generic 503
on DB errors. As with existing resource endpoints, current errors use
FastAPI's detail response; the global error envelope normalization remains
open. Live SQL smoke verification passed for AN-02b; guarded HTTP/auth integration remains pending; see
`BACKEND_STATUS.md`.

### AN-02c campaign reports

`GET /campaigns/{id}/report` returns a single owned campaign's report.
`GET /campaigns/report` returns the same shape across all owned campaigns
(the React All campaigns filter), excluding ungrouped links.
Both reuse the shared smart-link report filters, fields and top 20 rankings.
They add:

| Field | Meaning |
| --- | --- |
| `campaign_id`, `campaign_name` | Selected campaign metadata, both null for all campaigns |
| `total_links` | All current active/disabled member links, independent of dates |
| `links` | Member link rows {id, short_code, title, campaign_id, clicks}, including zero-click links |
| `next_after_id` | Last returned ID if another page exists, null otherwise |

Member page parameters: `after_id=0` by default, `limit=25` (1–100).
Pass the returned next_after_id as after_id to continue under the same
filters. This explicit keyset parameter is local to campaign reports.
Totals and rankings always cover the whole filtered scope; separate page
requests may reflect newly recorded taps or membership edits.

**Current membership only (FR-07):** links reassigned to a campaign bring
their retained history into that group, independent of the historical
click_events.campaign_id. Deleted and ownerless links are excluded; disabled
links retain history. Campaign and link owner are checked within the same
SQL snapshot. A missing or inaccessible single campaign returns the same
404. Empty valid scopes return zero-filled reports. The 5s timeout and
generic DB-error rollback behavior apply to JSON and CSV. Global error
envelope normalization remains pending. See BACKEND_STATUS.md for verification evidence.

## 6. Bio pages (`/bio`)

All routes require a bearer token and are owner scoped: a page is only ever addressed through the account that owns it, so there is no id that could point at another creator's page.

| Method | Path | Body → Response | Notes |
| --- | --- | --- | --- |
| GET | `/bio/username-available?u=` | `{available: bool, reason: "invalid"\|"reserved"\|"taken"\|null, message: string\|null}` | Debounced UX check; **not a reservation** — the unique constraint decides a race. The caller's own username reports as available. |
| PUT | `/bio/profile` | profile fields → `BioProfileOut` | `201` on the first call, `200` afterwards; `409 username_taken`; `422 username` when creating without one; `403` when an unverified account tries to claim or publish. `username` stays required for creation. |
| GET | `/bio/profile` | → `BioProfileOut` + `blocks[]` | `404 profile_not_claimed` before the first `PUT`; another creator's page is never visible |
| PUT | `/bio/document` | `{version, profile, blocks?}` → `BioProfileOut` | Atomic editor save. Returns `201` on claim and `200` afterwards. |
| POST | `/bio/blocks` | `{type, title?, url?, short_link_id?, payload?, is_visible?}` → 201 block | Appended at the end; ≤50 blocks (`422`); exact block types per BIO_PAGES.md §2.2 |
| PATCH | `/bio/blocks/{id}` | partial → 200 block | Merged with the stored block, then validated as a whole; changing `type` clears the fields and payload of the old type |
| POST | `/bio/blocks/reorder` | `{ordered_ids: [...]}` → 204 | Must list **every** block of the page exactly once; one transaction, dense `0..n-1` |
| DELETE | `/bio/blocks/{id}` | → 204 | Remaining blocks are renumbered, so no gaps accumulate |
| GET | `/bio/themes` | → 10 preset documents | **Public** (no token): the editor, the marketing gallery and the renderer read one registry. Each entry carries its tokens plus resolved `css_variables` |
| GET | `/bio/analytics` | `BioAnalyticsOut` | `?from=&to=&include_bots=` |

The private profile and document responses include an opaque `version` covering
the profile and ordered blocks. Send `null` to claim a page or the last saved
version to edit it. A stale version returns `409` before changes are applied.
Send the complete ordered block list to replace it. Retained blocks carry their
existing IDs, new blocks omit IDs, and an empty list clears the page. Omit
`blocks` for a profile-only edit such as unpublishing. Validation, ownership,
profile edits, ordering, and publication share one transaction.

**AN-02d bio analytics contract:** the authenticated owner's page (including
retained draft history). Inclusive Asia/Kolkata dates; both or neither
`from` and `to` (1–92 days, default last 30 calendar days including today);
`include_bots=false` by default. No profile returns HTTP 200 with null
profile_id/username and an empty, zero-filled report.

- `page_views`, `block_clicks`, `engagement_rate`, known/excluded bot views
  and block clicks; daily rows contain date, page_views, block_clicks.
- `referrers` (host), `source_apps` (app), `devices.device_type` and
  `devices.os` (label), `countries` (country): each row has views and
  is_other; top 20 known + null unknown + Other. Each sums to page_views.
  Bio events have no browser data.
- `blocks`: up to 50 current blocks (id, type, title, is_visible, clicks,
  ctr, share_percent), including hidden and zero-click rows. `top_blocks`:
  top 20 positive-click rows; order by clicks descending then ID.
  `unattributed_block_clicks` includes clicks not attributable to a returned
  current owned block (e.g. deleted blocks), with no foreign metadata.
- Engagement and block CTR are clicks/views × 100, may exceed 100%, and
  are null for zero views. Shares use all block clicks as denominator;
  zero when no clicks. Definitions accompany the response.
- One owner-scoped SQL snapshot and 5s timeout, generic 503 on SQL failure.
  Live populated PostgreSQL SQL smoke verification passed; guarded HTTP/auth integration remains pending. See BACKEND_STATUS.md.

Block rules worth knowing:

- `link` needs a `title` and a `url`; `payload` is `{style: normal|featured, thumbnail?}`.
- `smart_link_ref` needs `short_link_id` **of the caller's own link**; another creator's id answers `404`, like an id that does not exist.
- `header`/`text` need `payload.text` (120/300 chars), `image` needs `payload.image_url` + `payload.alt` (+ optional `link_url`), `video_embed` needs `payload.provider` (`youtube|instagram|tiktok`) + `payload.video_url`, `social_icons` and `divider` carry no payload.
- Every URL in a block obeys the smart-link destination policy (FR-12): http(s) only, no credentials, no loopback/private literal, no LinkPulse host.
- A page may hold **one** `social_icons` row; a second one answers `409`.
- Unknown payload keys answer `422`.
- Deleting a smart link nulls `short_link_id` on the blocks that referenced it and hides them, so a page never renders a dead button.

```json
{"id": 4, "type": "link", "sort_order": 0, "title": "My site",
 "url": "https://example.com", "short_link_id": null,
 "payload": {"style": "normal"}, "is_visible": true}
```


`PUT /bio/profile` semantics: fields that are **omitted keep their stored value**; a field sent as `null` clears it. This keeps a stale second tab from blanking a page it loaded earlier. `username` is normalized to lowercase, must match `^[a-z0-9_.]{3,30}$`, and must not be a reserved word.

Theme rules (`theme: {preset, overrides}`, BIO_PAGES.md §3):

- `preset` must be one of the ten ids from `GET /bio/themes`; anything else is `422`.
- `overrides` accepts only `background`, `button`, `colors` and `font`, and only the tokens documented in the shared JSON Schema (`schemas/bio-theme.schema.json`, exported from `app/themes.py`). An unknown key or a non-hex colour is `422` with a field location.
- The free tier uses the four free presets and **no overrides**: a paid preset or any override answers `403`.
- A theme whose body text or button label would fall below WCAG AA (4.5:1) on either background stop answers `422`, naming the ratio.
- Overrides are stored with their wire aliases and without nulls, so `GET /bio/profile` returns exactly what was accepted.

```json
{
  "id": 1, "username": "shahil", "display_name": "Shahil", "bio": "…",
  "avatar_url": null,
  "social_icons": [{"platform": "instagram", "url": "https://instagram.com/…"}],
  "theme": {"preset": "midnight", "overrides": {}},
  "seo_title": null, "seo_description": null,
  "status": "draft", "created_at": "…", "updated_at": "…", "blocks": []
}
```


## 7. Public surface (no auth)

| Route | Served by | Behavior |
| --- | --- | --- |
| `GET /{short_code}` | FastAPI redirect service | Deep-link pipeline (DEEP_LINKING_ENGINE.md §2): 302 / intent / interstitial / OG-for-bots. Unknown → generic 404 HTML |
| `HEAD /{short_code}` | FastAPI | 200/404 headers only, never counted |
| `POST /api/v1/events/beacon` | FastAPI | `{code, action}` → 204; rate-limited; payload allow-list only |
| `GET /@{username}` | Next.js public app | SSR bio page from `u/[username]` (BIO_PAGES.md); unknown → branded 404; canonical `/@username` via middleware |
| `GET /api/v1/public/bio/{username}` | FastAPI | Published page + blocks + resolved theme; `Cache-Control: s-maxage=60`; 404 for draft/unknown |
| `POST /api/v1/public/bio/{username}/page-view` | FastAPI | 204; records one `page_view` event with parsed UA facts; rate-limited; CORS allows only `BIO_EVENT_ORIGINS` |
| `POST /api/v1/public/bio/{username}/block-click` | FastAPI | `{block_id}` → 204 block_click event; rate-limited; CORS allowlist |
| `GET /api/v1/bio/themes` | FastAPI | Public preset gallery (10 documents); no token |

### Cross-origin beacons

The bio page renders on the web origin but sends its two beacons directly to the API. The API enables CORS only when `BIO_EVENT_ORIGINS` is set, only for `POST`, only `Content-Type`, and never credentials. Before production, set the origins explicitly and move the per-process rate limiter to a shared store (FR-17).

## 8. Limits (defaults, tune before launch — FR-17)

| Bucket | Limit |
| --- | --- |
| Signup / login / recovery per IP | 10 / 15 min |
| Link creation per account | 30 / hour, 200 / day, plan caps total (free: 20 live links) |
| Redirects per code per IP | 120 / min (abuse guard; legit viral bursts unaffected) |
| Beacon per IP | 60 / min |
| Analytics queries per account | 60 / min |
| Bio block-click posts per IP | 60 / min |

## 9. Versioning & deprecation

URL-major versioning (`/api/v1`). Breaking changes get `/api/v2` alongside; deprecations announced via release notes with ≥60-day overlap. The redirect path (`/{code}`, `/@user`) is never versioned and never broken.
