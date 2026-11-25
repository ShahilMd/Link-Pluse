# LinkPulse — API Specification v2

**Version:** 1.0 · **Date:** November 22, 2026 · **Status:** Contract design. Document exact status codes and payload bounds in FastAPI schemas as each endpoint is implemented (PRD §7 note).

Base: `https://api.linkpulse.example/api/v1` (placeholder until domain decision). Auth: session cookie (`__Host-` prefix, HttpOnly, SameSite=Lax, Secure) for the dashboard. All JSON. All times UTC ISO-8601.

## 1. Conventions

- **Errors:** `{"error": {"code": "alias_taken", "message": "…", "details": {...}}}` with correct HTTP status. 4xx = client problem, 5xx = ours.
- **Pagination:** `?cursor=<opaque>&limit=<1..100>` (default 25) → `{"items": [...], "next_cursor": null|string}`.
- **Rate limits:** per FR-12; responses include `Retry-After` on 429. Public endpoints limit by IP bucket, authenticated by account.
- **Idempotency:** POSTs accept `Idempotency-Key` header (24h dedupe) on create endpoints.
- **Owner scoping:** every resource route checks ownership (FR-02); cross-owner access returns 404 (non-disclosing).

## 2. Auth (`/auth`)

| Method | Path | Body → Response | Notes |
| --- | --- | --- | --- |
| POST | `/auth/signup` | `{email, password, display_name?}` → 201 `{message}` | Sends verification email; duplicate email returns the same 201 (non-disclosing, FR-01) |
| POST | `/auth/verify-email` | `{token}` → 200 / 400 `token_invalid_or_expired` | Single-use |
| POST | `/auth/resend-verification` | `{email}` → 200 always | Rate-limited |
| POST | `/auth/login` | `{email, password}` → 200 + session cookie / 401 generic | Login throttling + lockout backoff |
| POST | `/auth/logout` | → 204 | Revokes session |
| POST | `/auth/forgot-password` | `{email}` → 200 always | |
| POST | `/auth/reset-password` | `{token, new_password}` → 200 / 400 | Revokes all sessions |
| GET | `/auth/me` | → `{id, email, display_name, plan, email_verified}` | 401 when anonymous |

## 3. Smart links (`/links`)

| Method | Path | Body → Response | Notes |
| --- | --- | --- | --- |
| POST | `/links` | `{original_url, title?, alias?, campaign_id?, deep_link_enabled?, og_*?}` → 201 `LinkOut` | Alias 3–12 `[a-z0-9-]`, lowercase; 409 `alias_taken`; bounded collision retry (FR-04) |
| GET | `/links` | `?q=&campaign_id=&status=&cursor=` → page of `LinkOut` | Owner's only |
| GET | `/links/{id}` | → `LinkOut` | |
| PATCH | `/links/{id}` | `{title?, original_url?, campaign_id?, deep_link_enabled?, og_*?}` → `LinkOut` | Destination edits keep history (disclosed, FR-05) |
| POST | `/links/{id}/deactivate` / `/activate` | → `LinkOut` | Disabled → public generic 404 |
| DELETE | `/links/{id}` | → 204 | Soft delete + tombstone; confirm in UI |

`LinkOut`: `{id, short_code, short_url, original_url, title, campaign_id, status, deep_link_enabled, og_title, og_description, og_image, created_at, updated_at, total_clicks_30d}`

## 4. Campaigns (`/campaigns`)

Standard owner CRUD: `POST /campaigns`, `GET /campaigns`, `PATCH /campaigns/{id}` (rename), `DELETE /campaigns/{id}` (links become ungrouped, FR-07). Body `{name}` ≤80 chars, unique per owner.

## 5. Analytics

| Method | Path | Response | Filters |
| --- | --- | --- | --- |
| GET | `/links/{id}/analytics` | `AnalyticsOut` | `?from=&to=` (≤92 days, Asia/Kolkata calendar) |
| GET | `/campaigns/{id}/report` | totals + per-link rows | same |
| GET | `/campaigns/{id}/report.csv` | CSV download | same (FR-10 safety rules) |
| GET | `/analytics/overview` | today/yesterday, 7-day series, top links, deep-link estimate | — |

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

## 6. Bio pages (`/bio`)

All routes require a bearer token and are owner scoped: a page is only ever addressed through the account that owns it, so there is no id that could point at another creator's page.

| Method | Path | Body → Response | Notes |
| --- | --- | --- | --- |
| GET | `/bio/username-available?u=` | `{available: bool, reason: "invalid"\|"reserved"\|"taken"\|null, message: string\|null}` | Debounced UX check; **not a reservation** — the unique constraint decides a race. The caller's own username reports as available. |
| PUT | `/bio/profile` | profile fields → `BioProfileOut` | `201` on the first call, `200` afterwards; `409 username_taken`; `422 username` when creating without one; `403` when an unverified account tries to claim or publish. `username` stays required for creation. |
| GET | `/bio/profile` | → `BioProfileOut` + `blocks[]` | `404 profile_not_claimed` before the first `PUT`; another creator's page is never visible |
| POST | `/bio/blocks` | `{type, title?, url?, short_link_id?, payload?, is_visible?}` → 201 block | Appended at the end; ≤50 blocks (`422`); exact block types per BIO_PAGES.md §2.2 |
| PATCH | `/bio/blocks/{id}` | partial → 200 block | Merged with the stored block, then validated as a whole; changing `type` clears the fields and payload of the old type |
| POST | `/bio/blocks/reorder` | `{ordered_ids: [...]}` → 204 | Must list **every** block of the page exactly once; one transaction, dense `0..n-1` |
| DELETE | `/bio/blocks/{id}` | → 204 | Remaining blocks are renumbered, so no gaps accumulate |
| GET | `/bio/themes` | → 10 preset documents | **Public** (no token): the editor, the marketing gallery and the renderer read one registry. Each entry carries its tokens plus resolved `css_variables` |
| GET | `/bio/analytics` | views series, block CTR table | `?from=&to=` |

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
- `overrides` accepts only `background`, `button`, `colors` and `font`, and only the tokens documented in the shared JSON Schema (`web/src/lib/theme.schema.json`, exported from `app/themes.py`). An unknown key or a non-hex colour is `422` with a field location.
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
| `GET /@{username}` | Next.js public app | SSR bio page (BIO_PAGES.md); unknown → branded 404 |
| `POST /api/v1/public/bio/{username}/block-click` | FastAPI | `{block_id}` → 204 block_click event; rate-limited |
| `GET /api/v1/bio/themes` | FastAPI | Public preset gallery (10 documents); no token |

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
