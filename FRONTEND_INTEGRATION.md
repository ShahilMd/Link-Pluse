# LinkPulse — Frontend API integration guide

**Contract snapshot: December 5, 2026 · Backend migration: `20261204_06`**

This guide describes the routes that exist in the FastAPI source today, and how
to connect the React/Vite dashboard in `/home/shahil/Coding/linkpluse_web`.
The old Next.js-specific instructions in some design docs are historical.
The API source and its generated OpenAPI schema are authoritative; this guide
distinguishes implemented contracts from proposed frontend integration work.

## 1. Integration status and development order

| Slice | Frontend surface | Backend status | Frontend action |
| --- | --- | --- | --- |
| FE-01 | Session and API transport | Account bridge exists; resource bridge missing | Extend identity server, shared typed API client, errors |
| FE-02 | Smart links | Create/list/detail/edit/activate/deactivate/delete implemented | Replace local link drafts with server resources |
| FE-03 | Campaigns | CRUD and current-membership reports implemented | Persist campaigns and link assignments |
| FE-04 | Bio editor | Profile, themes and block CRUD/reorder implemented | Claim, edit, save, publish |
| FE-05 | Public bio | Published JSON and visitor beacons implemented | Build public renderer and page route |
| FE-06 | Overview and analytics | AN-02a–d implemented; b/c/d live SQL smoke passed | Connect all report scopes, filters and charts |
| FE-07 | CSV and remaining settings | Not implemented as live APIs | Keep unavailable until backend slices land |

The existing dashboard uses drafts/illustrative data. Do not replace an
unavailable metric with zero: zero is a valid **successful** response only.
AN-02b/c/d passed real PostgreSQL empty/populated smoke checks; full guarded
HTTP/auth integration, performance and real-device deep-link gates remain.
See [BACKEND_STATUS.md](BACKEND_STATUS.md) for evidence.

## 2. Run services and inspect contracts

Backend (from the backend repository):

```bash
uv sync
uv run poe db-current    # expected 20261204_06 (head) on migrated dev DB
uv run poe dev           # http://127.0.0.1:5001
```

The development database must already be migrated. If behind, confirm the
target and back it up before running the existing reviewed resource migration.
Do not redirect the destructive pytest suite to the live Supabase database.
Do not run auth migrations through Alembic.

Frontend (from the React repository):

```bash
pnpm install
pnpm --dir auth-service install --frozen-lockfile
pnpm dev                 # identity service :3000 and Vite :5173
pnpm build
```

Use the configured identity database and existing identity migration procedure
in the frontend README. The auth server must be reachable by FastAPI for JWKS.

| Setting | Backend `.env` example |
| --- | --- |
| `DATABASE_URL` | Existing server-side resource DB connection |
| `PUBLIC_BASE_URL` | `http://localhost:5001` (or deployed short-link origin) |
| `AUTH_JWKS_URL` | `http://localhost:3000/api/auth/jwks` |
| `AUTH_ISSUER`, `AUTH_AUDIENCE` | `http://localhost:3000` (exact auth base URL) |
| `BIO_EVENT_ORIGINS` | `http://localhost:5173` (comma-separated public renderer origins) |

Frontend ignored `.env.local` / identity server: `BETTER_AUTH_URL=http://localhost:3000`,
`FRONTEND_ORIGIN=http://localhost:5173`, `AUTH_PORT=3000`,
`API_BASE_URL=http://127.0.0.1:5001`, plus server secrets and configured Google/Resend.
Keep all credentials server-side. Use the same hostname for browser and auth
origin in development; don't mix `localhost` and `127.0.0.1` for browser cookies.
In production the SPA and auth/BFF must share the same HTTPS public origin.

FastAPI's interactive docs: `http://127.0.0.1:5001/docs`.
Machine-readable: `http://127.0.0.1:5001/openapi.json` (generated from actual models).
Use it to generate/validate TypeScript contracts; do not assume every semantic
rule is in JSON Schema because validators, ownership and lifecycle checks run server-side.
Operational checks: GET `/health` → `{"status":"OK"}`;
GET `/health/db` → `{"database":"connected"}` or 503. Not dashboard user APIs.

## 3. Authentication and the missing resource bridge (FE-01)

### Current behavior

Browser → Vite/reverse proxy → Better Auth Node service → FastAPI.

- `auth-service/http-server.mjs` exposes `GET /api/account/me`. It reads the
  cookie with `auth.api.getSession({headers})`, obtains a server-side RS256 JWT
  using `auth.api.getToken({headers})`, and calls `GET /api/v1/links/me`
  with `Authorization: Bearer <JWT>`. FastAPI verifies JWKS, issuer, audience
  and expiry, and mirrors the creator. JWT lifetime: 15 minutes.
- Existing browser client is `src/lib/auth-client.ts`, which uses
  `credentials: "same-origin"`. `DashboardPage.tsx` handles session status.
- `/api/auth/token` is intentionally disabled. Never enable it for the SPA,
  return resource JWTs in responses, or store them in local/session storage.
- Vite currently proxies only `/api/auth` and `/api/account` to the identity
  service. Direct cross-origin calls to private FastAPI endpoints will not
  work: FastAPI CORS is scoped to public POST beacons and disallows credentials.

Current browser auth endpoints:

| Method | Browser path | Purpose |
| --- | --- | --- |
| GET | `/api/account/capabilities` | `{google: boolean, magicLink: boolean}` |
| POST | `/api/auth/sign-in/social` | Google OAuth initiation; existing helper supplies callbacks |
| POST | `/api/auth/sign-in/magic-link` | `email, callbackURL, newUserCallbackURL, errorCallbackURL`; email TTL 10 min |
| GET | `/api/auth/callback/google` | Google callback (provider-managed) |
| GET | `/api/auth/magic-link/verify` | Verification redirect only; never expose token |
| GET | `/api/auth/error` | Auth errors (handled by auth flow) |
| POST | `/api/auth/sign-out` | End session; existing helper |
| GET | `/api/account/me` | Session + resource profile or 401; 503 keeps user identity with profile null |
| GET | `/api/auth/jwks` | Public signing keys for FastAPI, not a dashboard call |

```ts
type Account = {
  user: { name: string; email: string; emailVerified: boolean };
  profile: { id: string; plan: string; email_verified: boolean } | null;
  message?: string;
};
```

Identity service health is GET `/health` on the identity service itself.
Password-based authentication is disabled. The verified identity session is
authoritative for login; a resource-profile 503 does not mean sign-out.

### Required frontend-side implementation (not yet present)

Add an explicit, allowlisted server bridge, e.g. `/api/resource/*` under
`auth-service/http-server.mjs`. Add the same prefix to the existing Vite proxy
and production reverse-proxy rules. The convention in the rest of this guide:
**browser `/api/resource/links` → server `/api/v1/links`**; similarly for
campaigns, bio and analytics. Do not implement an arbitrary-URL forwarding proxy.

Bridge request flow:

1. Match method and decoded route against the private API inventory below
   (including numeric identifiers). Deny unknown paths, traversal, absolute URLs,
   encoded path separators and unsupported method combinations.
2. For POST/PUT/PATCH/DELETE, require the exact trusted frontend Origin, enforce
   JSON where a body is expected, a bounded body size, and normal auth/CSRF
   protections. Never let a supplied Host determine the upstream origin.
3. Resolve the cookie session and mint a current JWT on the server (same
   existing calls as /api/account/me). Return 401 if session absent.
4. Forward only the allowlisted path, query, approved request body and
   `Authorization: Bearer <server token>` to configured `API_BASE_URL`.
   Do not forward browser cookies, arbitrary Authorization, or hop-by-hop
   headers. Set timeout, `redirect:"error"`, no JWT logging.
5. Preserve upstream HTTP status, JSON body and `Retry-After` when applicable.
   A 204 is an empty body; do not JSON-encode it. Set `Cache-Control: no-store`
   for private data. Return generic 503 on upstream/network failure.
6. Treat a resource 401 with a current cookie session as a bridge/auth config
   issue (refresh/revalidate once; don't loop). Never expose the server JWT.
   Invalidate all account-scoped UI cache on sign-out/account change.

Public themes and bio read are separate, allowlisted unauthenticated GET
routes. For a Vite SPA, use a public same-origin reverse proxy (e.g.
`/api/public/themes` → `/api/v1/bio/themes` and
`/api/public/bio/{username}` → `/api/v1/public/bio/{username}`) or a server renderer. These are proposed
proxy paths, not current server routes. Visitor beacons can use the configured
FastAPI CORS path directly with no credentials; see §8.

### Suggested shared React client

Place in `src/lib/resource-client.ts` **after** the bridge exists:

```ts
export class ApiError extends Error {
  constructor(public status: number, public payload: unknown) {
    super(`Resource API returned ${status}`);
  }
}
export async function resource<T>(
  path: string, init: RequestInit = {},
): Promise<T> {
  const headers = new Headers(init.headers);
  if (init.body != null) headers.set("Content-Type", "application/json");
  const response = await fetch(`/api/resource${path}`, {
    ...init, headers, credentials: "same-origin", cache: "no-store",
    signal: init.signal ?? AbortSignal.timeout(15000), redirect: "error",
  });
  if (response.status === 204) return undefined as T;
  const payload = await response.json().catch(() => null);
  if (!response.ok) throw new ApiError(response.status, payload);
  return payload as T; // Add runtime response validation (e.g. zod) before use.
}
```

Call with paths like `resource<LinkPage>("/links?limit=25")`. Abort
stale requests when filters change. React Query/TanStack Query is a recommended
option (not currently installed); plain React hooks are also viable. Keep
server data separate from unsaved form state. Retry reads only with a bounded
policy, not mutations automatically: server idempotency keys aren't enforced.

### Response/error conventions (actual API)

Success JSON uses snake_case; integers are numeric IDs except the UUID string
account ID. Dates/timestamps are not formatted display strings. The resource
API does not currently use the planned universal error envelope:
FastAPI `{"detail":"..."}` and 422 arrays `{"detail":[{loc,msg,type,...}]}`
are real responses. Auth bridge errors use `{"message":"..."}`.
Normalize both, including a future `error.message` structure, in one client.
Use text rendering, not HTML. Do not echo Pydantic error inputs or auth secrets.

| Status | UI response |
| --- | --- |
| 200 / 201 | Update cache from returned server document; 201 means created |
| 204 | Success; no response JSON; invalidate/refetch as needed |
| 400 | Invalid link list cursor; reset pagination |
| 401 | Recheck identity; signed-out → login, clear private state |
| 403 | Verification or plan gate; show server message |
| 404 | Missing or inaccessible resource; don't infer another owner's identity |
| 409 | Alias/campaign name/username conflict, or duplicate social row |
| 422 | Invalid payload/filter, range or block constraints; inline form errors |
| 429 | Respect Retry-After if present; do not flood requests |
| 503 / network | Preserve draft and last valid result labeled stale, offer retry |

## 4. Smart links (FE-02)

Backend prefix: `/api/v1`. All rows below require bearer JWT via the bridge.

| Method | Backend path | Request | Response |
| --- | --- | --- | --- |
| GET | `/api/v1/links/me` | — | MeResponse, 200 |
| POST | `/api/v1/links` | ShortLinkCreate | LinkOut, 201 |
| GET | `/api/v1/links` | limit, cursor, q, status, campaign_id | LinkPage, 200 |
| GET | `/api/v1/links/{link_id}` | numeric ID | LinkOut, 200 |
| PATCH | `/api/v1/links/{link_id}` | ShortLinkPatch | LinkOut, 200 |
| POST | `/api/v1/links/{link_id}/activate` | no body | LinkOut, 200 |
| POST | `/api/v1/links/{link_id}/deactivate` | no body | LinkOut, 200 |
| DELETE | `/api/v1/links/{link_id}` | no body | 204 |
| GET | `/api/v1/links/{link_id}/analytics` | report filters in §7 | AnalyticsOut, 200 |

```ts
type LinkStatus = "active" | "disabled" | "deleted";
type MeResponse = {
  id: string; email: string; display_name: string | null;
  plan: string; email_verified: boolean;
};
type ShortLinkCreate = {
  original_url: string;
  title?: string | null;
  alias?: string | null;
  campaign_id?: number | null;
  deep_link_enabled?: boolean;
  og_title?: string | null;
  og_description?: string | null;
  og_image?: string | null;
};
type ShortLinkPatch = Partial<Omit<ShortLinkCreate, "alias">>;
type LinkOut = {
  id: number; short_code: string; short_url: string; original_url: string;
  title: string | null; campaign_id: number | null; status: LinkStatus;
  deep_link_enabled: boolean; og_title: string | null;
  og_description: string | null; og_image: string | null;
  created_at: string; updated_at: string; total_clicks_30d: number;
};
type LinkPage = { items: LinkOut[]; next_cursor: string | null };
```

Example create:

```json
{
  "original_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
  "title": "Latest video",
  "alias": "latest-video",
  "campaign_id": null,
  "deep_link_enabled": true
}
```

Constraints: HTTP(S) destinations, max 2048 by default; no credentials,
local/private literal hosts or own LinkPulse host. The API does not fetch
submitted URLs. Alias optional, trimmed/lowercased, 3–12 lowercase letters,
digits and hyphens, reserved names rejected; omit or null for auto-generated
7-character code. Alias cannot change after creation. Title ≤120, OG title
≤200, description ≤300, image URL ≤2048. Creation requires verified email.
Omitted PATCH fields stay unchanged; null clears nullable fields, not URL or
deep_link_enabled. Server validates campaign ownership. Duplicate alias is 409.

List example: `/api/resource/links?limit=25&q=video&status=active&campaign_id=12`.
Limit 1–100 (default 25); send returned opaque next_cursor for continuation
under identical filters, stop on null. Reset cursor on any filter change.
Default list hides deleted, optional status active/disabled/deleted. Search
matches title, destination, short code; q max120. Sorted by numeric ID ascending.
There is no server sort/routing toggle filter or ungrouped-only query yet;
client-side filter/sort is correct only over *fully loaded* data, not a single page.

UI: `SmartLinksPage.tsx`, `LinkDraftForm.tsx`, `smart-links-model.ts` and
`DashboardPage.tsx`. Map persisted numeric IDs, not UUID draft IDs. Copy
`short_url`, never original_url for a published link. Disable/activate via
dedicated actions; deleted links cannot be mutated again but can be read by
the owner (including per-link retained report). Deleted excluded from
workspace reports. Existing 30-day list counts are rolling 30×24h from UTC
now; analytics uses local calendar days, so near boundaries they may differ.
Refetch links and overview/analytics on writes. Confirm deletion and retain
draft on validation failure.

## 5. Campaigns (FE-03)

| Method | Backend path | Request | Response |
| --- | --- | --- | --- |
| POST | `/api/v1/campaigns` | `{"name":"Launch"}` | CampaignOut, 201 |
| GET | `/api/v1/campaigns` | — | CampaignOut[], 200 |
| PATCH | `/api/v1/campaigns/{campaign_id}` | `{"name":"New name"}` | CampaignOut, 200 |
| DELETE | `/api/v1/campaigns/{campaign_id}` | — | 204 |
| GET | `/api/v1/campaigns/{campaign_id}/report` | §7 filters, limit, after_id | CampaignAnalyticsOut, 200 |
| GET | `/api/v1/campaigns/report` | same | CampaignAnalyticsOut (all), 200 |

```ts
type CampaignOut = { id: number; name: string; created_at: string };
```

Name trimmed, nonblank, ≤80, unique per owner; 409 on collision. Campaign
writes require verified email. No GET single-campaign detail route;
load list and find by ID. List has no server pagination or counts.

Assign using PATCH link `{"campaign_id": 12}` or create link with campaign_id.
Ungroup with `{"campaign_id": null}`. Selecting links from another campaign
moves them. Deleting a campaign ungroups links, does not delete them.
The editor sends one campaign POST or PATCH with `add_link_ids` and, on
edit, `remove_link_ids`. The name and membership changes commit together.
Refresh campaign and link state after the request. Use correct
pagination when loading link choices. For counts use each campaign report's
`total_links`, or derive from complete owner inventory; avoid unbounded N+1
report calls for large lists. Current membership determines reports, not
event-time snapshot. Show that label so moves aren't surprising.

UI: `CampaignsPage.tsx`, `campaigns-model.ts`, `DashboardPage.tsx`.
Replace campaignDraftId with persisted numeric campaign_id via boundary
adapter. Invalidate reports, links and overview when assignments change.

## 6. Bio editor (FE-04)

| Method | Backend path | Request | Response |
| --- | --- | --- | --- |
| GET | `/api/v1/bio/themes` | none (public) | ThemePresetOut[], 200 |
| GET | `/api/v1/bio/username-available` | u | UsernameAvailability, 200 |
| GET | `/api/v1/bio/profile` | none | BioProfileOut, 200; 404 if unclaimed |
| PUT | `/api/v1/bio/profile` | BioProfileUpdate | BioProfileOut, 201 first / 200 update |
| POST | `/api/v1/bio/blocks` | BioBlockCreate | BioBlockOut, 201 |
| PATCH | `/api/v1/bio/blocks/{block_id}` | BioBlockUpdate | BioBlockOut, 200 |
| POST | `/api/v1/bio/blocks/reorder` | ordered_ids | 204 |
| DELETE | `/api/v1/bio/blocks/{block_id}` | none | 204 |
| GET | `/api/v1/bio/analytics` | §7 report filters | BioAnalyticsOut, 200 |

Except themes all are authenticated and scoped to the session owner. Never
send profile owner IDs. Username is lowercase, trimmed, 3–30 letters/digits/
underscores/dots; reserved values rejected. Availability is advisory:
`{available:boolean, reason:"invalid"|"reserved"|"taken"|null, message:string|null}`.
Debounce/check latest request, final PUT can still 409. First claim requires
username + verified email. Publishing requires verified email.
`GET profile` 404 means show claim form, not sign-out.

```ts
type SocialIcon = {
  platform: "instagram" | "youtube" | "tiktok" | "x" | "facebook" |
    "spotify" | "telegram" | "whatsapp" | "email" | "website";
  url: string;
};
type BioTheme = { preset: string; overrides: ThemeOverrides };
type ThemeOverrides = {
  background?: { type?: "solid" | "gradient"; from: string; to?: string | null } | null;
  button?: { style?: "filled" | "outline" | "soft-shadow" | "hard-shadow" | "glass" | null;
    radius?: "none" | "sm" | "md" | "full" | null; shadow?: "none" | "soft" | "hard" | null } | null;
  colors?: { bg?: string | null; button_bg?: string | null; button_text?: string | null;
    text?: string | null; accent?: string | null } | null;
  font?: "inter" | "space-grotesk" | "dm-sans" | "plus-jakarta-sans" | "sora" | "fraunces" | null;
};
type BioProfileUpdate = {
  username?: string; display_name?: string | null; bio?: string | null;
  avatar_url?: string | null; social_icons?: SocialIcon[] | null;
  theme?: BioTheme | null; seo_title?: string | null; seo_description?: string | null;
  status?: "draft" | "published";
};
type BlockType = "link" | "smart_link_ref" | "header" | "text" |
  "image" | "video_embed" | "social_icons" | "divider";
type BioBlockOut = {
  id: number; type: BlockType; sort_order: number; title: string | null;
  url: string | null; short_link_id: number | null;
  payload: Record<string, unknown>; is_visible: boolean;
};
type BioBlockCreate = {
  type: BlockType; title?: string | null; url?: string | null;
  short_link_id?: number | null; payload?: Record<string, unknown>;
  is_visible?: boolean;
};
type BioBlockUpdate = Partial<BioBlockCreate>;
type BioProfileOut = {
  id: number; username: string; display_name: string | null; bio: string | null;
  avatar_url: string | null; social_icons: SocialIcon[]; theme: BioTheme;
  seo_title: string | null; seo_description: string | null;
  status: "draft" | "published"; created_at: string; updated_at: string;
  blocks: BioBlockOut[];
};
type ThemePresetOut = {
  id: string; name: string; mood: string; free: boolean; background: Record<string, unknown>;
  text: string; button: Record<string, unknown>; accent: string; font: string;
  css_variables: Record<string, string>;
};
```

Example claim as draft:

```json
{
  "username": "creator.name",
  "display_name": "Creator",
  "bio": "All my links in one place.",
  "theme": {"preset":"midnight","overrides":{}},
  "status": "draft"
}
```

Example add block:

```json
{"type":"link","title":"My site","url":"https://example.com","payload":{"style":"featured"},"is_visible":true}
```

| Block type | Required fields | Optional payload |
| --- | --- | --- |
| link | title, url | style (normal/featured), thumbnail |
| smart_link_ref | short_link_id (owned; numeric) | none |
| header | payload.text ≤120 | none |
| text | payload.text ≤300 | none |
| image | payload.image_url, payload.alt ≤300 | link_url |
| video_embed | payload.provider (youtube/instagram/tiktok), payload.video_url | none |
| social_icons | empty payload, uses profile social_icons | none |
| divider | empty payload | none |

Unknown payload keys rejected. A page supports at most 50 blocks and only
one social_icons row; profile social_icons max 8. URL policies same as
smart links (email icon may be mailto). Display name max60, bio max160,
SEO title max70, SEO description max160. Theme catalogue 10 presets;
free/paid flag is server authority, creator/pro can use paid presets and
theme overrides, free plan cannot use overrides;
contrast check is enforced (422). Use returned css_variables for catalogue.
Never assume a frontend preview grants access to a paid preset.

PUT is partial: omission retains stored values; nullable fields can be
cleared, null social_icons clears list, null theme resets default, don't
send status null. Block PATCH replaces supplied payload object, not deep
merge; send complete effective payload when editing. Type change cleans
old type's fields; submit new required fields. Create appends, DELETE
renumbers; reorder submits every **persisted** block ID once (not only
visible ones), e.g. `{"ordered_ids":[12,10,11]}`. For empty list skip reorder.
The editor uses `PUT /api/v1/bio/document` with `{version, profile, blocks}`.
The initial claim uses `version: null`. Edits use the version returned by the
private profile read or previous save. The ordered blocks list contains
existing IDs for retained blocks and omits IDs for new blocks. A stale save
returns 409 and prompts a reload. Omit blocks for a status-only update.
Deleted or disabled Smart Links are omitted from public Bio pages.

UI: `BioPageEditor.tsx`, `BioPagePreview.tsx`, `bio-model.ts`,
`bio-themes.ts` and DashboardPage state. Replace static catalogue with API,
draft IDs with server IDs. Local preview sends no public beacons.

## 7. Reporting APIs (FE-06)

### Filters and endpoint selection

All private analytics reads use JWT via the bridge. For links/campaigns/bio,
omit dates together for last 30 **Asia/Kolkata calendar days** including
today, or pass both ISO local dates `from=YYYY-MM-DD&to=YYYY-MM-DD`.
Inclusive 1–92 days; reversed, invalid, partial or wider range → 422.
DB uses half-open UTC intervals; use date strings, not UTC instants.
`include_bots=false` default; true includes known bots in counts.

| UI scope | Backend endpoint | Response model |
| --- | --- | --- |
| Overview home | GET `/api/v1/analytics/overview` | OverviewAnalyticsOut (fixed 30d + 7d daily, no filter) |
| Smart links → All | GET `/api/v1/analytics/links` | AllLinksAnalyticsOut |
| Smart links → ID | GET `/api/v1/links/{link_id}/analytics` | AnalyticsOut |
| Campaigns → All | GET `/api/v1/campaigns/report` | CampaignAnalyticsOut |
| Campaigns → ID | GET `/api/v1/campaigns/{campaign_id}/report` | CampaignAnalyticsOut |
| Bio page | GET `/api/v1/bio/analytics` | BioAnalyticsOut |

Date helper for 7/30/90 selectors:

```ts
function analyticsQuery(days: 7 | 30 | 90, includeBots: boolean, now = new Date()) {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Kolkata", year: "numeric", month: "2-digit", day: "2-digit",
  }).formatToParts(now);
  const get = (type: string) => Number(parts.find(p => p.type === type)!.value);
  const end = new Date(Date.UTC(get("year"), get("month") - 1, get("day")));
  const start = new Date(end);
  start.setUTCDate(start.getUTCDate() - (days - 1));
  return new URLSearchParams({
    from: start.toISOString().slice(0, 10),
    to: end.toISOString().slice(0, 10), include_bots: String(includeBots),
  }).toString();
}
```

For example `/api/resource/analytics/links?from=2026-12-01&to=2026-12-05&include_bots=false`.
Use response range for chart labels. All daily rows are already sorted and
zero-filled. Avoid timezone conversion of returned date-only strings
(format with UTC or use string; dates already represent Kolkata days).
Reports use five-second SQL timeout; show retryable failure, not demo data.

### Smart-link and campaign response types

```ts
type ReportRange = { from: string; to: string; timezone: string };
type LinkDaily = { date: string; clicks: number; app_routing_attempts: number };
type Count<K extends string> = Record<K, string | null> & {
  clicks: number; is_other: boolean;
};
type DeepLinkAnalytics = {
  eligible: number; android_intent: number; ios_interstitial: number;
  interstitial_tap: number; web_fallback: number; direct_web_redirects: number;
  success_estimate: number | null;
};
type SmartLinkAnalyticsOut = {
  range: ReportRange; include_bots: boolean; total_clicks: number;
  known_bot_clicks: number; bot_clicks_excluded: number; daily: LinkDaily[];
  referrers: Count<"host">[]; source_apps: Count<"app">[];
  devices: {device_type: Count<"label">[]; os: Count<"label">[]; browser: Count<"label">[]};
  countries: Count<"country">[]; deep_link: DeepLinkAnalytics;
  definitions: Record<string, string>;
};
type AnalyticsOut = SmartLinkAnalyticsOut & {
  short_code: string; original_url: string; created_at: string;
};
type RankedLinkOut = { id: number; short_code: string; title: string | null; clicks: number };
type AllLinksAnalyticsOut = SmartLinkAnalyticsOut & { top_links: RankedLinkOut[] };
type CampaignLinkAnalyticsOut = RankedLinkOut & { campaign_id: number };
type CampaignAnalyticsOut = AllLinksAnalyticsOut & {
  campaign_id: number | null; campaign_name: string | null; total_links: number;
  links: CampaignLinkAnalyticsOut[]; next_after_id: number | null;
};
```

Counts are **recorded requests, not unique visitors**. Clicks = none +
android_intent + ios_interstitial events. Later interstitial_tap and
web_fallback events do not add clicks. Android intents and iOS interstitial
are routing attempts; success_estimate is a bounded, uncorrelated estimate
and null when no eligible events. direct_web_redirects is explicitly
non-bot action=none even if bots are included. Therefore not all counts
sum to total_clicks when including bots; don't fake a pie partition.
Traffic dimension sums match total_clicks. Each includes up to 20 known
categories plus null unknown and Other if necessary (`is_other=true`).
Use stable keys combining raw label + is_other; a real label "Other" and
the synthetic bucket can coexist. Country codes approximate ISO-2.
Rankings up to 20 clicked links (count descending, ID ascending).
Per-link does not return top_links; show that selected link with total,
using existing LinkOut ID/title only if positive clicks. Campaign reports:
current assigned active/disabled links, no ungrouped/deleted/ownerless links;
single campaign unknown or inaccessible returns same 404.
`campaign_id/name` null means all groups, not ungrouped. `links` includes
zero-click members, ascending ID. `total_links` independent of dates.
For member table, `limit=25` (1–100), `after_id=0`; pass
next_after_id for next page. Totals/top_links remain whole-scope metrics,
not page totals. This pagination is distinct from opaque link-list cursor.

### Bio reporting response

```ts
type BioDaily = { date: string; page_views: number; block_clicks: number };
type ViewCount<K extends string> = Record<K, string | null> & {
  views: number; is_other: boolean;
};
type BioBlockAnalyticsOut = {
  id: number; type: string; title: string | null; is_visible: boolean;
  clicks: number; ctr: number | null; share_percent: number;
};
type BioAnalyticsOut = {
  profile_id: number | null; username: string | null; range: ReportRange;
  include_bots: boolean; page_views: number; block_clicks: number;
  engagement_rate: number | null; known_bot_views: number;
  known_bot_block_clicks: number; bot_views_excluded: number;
  bot_block_clicks_excluded: number; daily: BioDaily[];
  referrers: ViewCount<"host">[]; source_apps: ViewCount<"app">[];
  devices: {device_type: ViewCount<"label">[]; os: ViewCount<"label">[]};
  countries: ViewCount<"country">[]; blocks: BioBlockAnalyticsOut[];
  top_blocks: BioBlockAnalyticsOut[]; unattributed_block_clicks: number;
  definitions: Record<string, string>;
};
```

No profile → 200 with null profile_id/username and zero counts; display claim
CTA. Claimed draft with history can return data, though public page is 404.
Traffic buckets sum to page_views (not block_clicks), count field `views`
(not clicks); no browser dimension recorded. Per-block CTR and aggregate
engagement = recorded clicks/views ×100, may exceed 100%, null if zero views
(render "— / no views", not 0%). Current block table max50 including hidden
and zero-click; top_blocks up to20 positive counts; use title or type fallback.
Deleted/missing block history remains as unattributed_block_clicks; no private
or foreign block metadata is leaked. Show unattributed total separately or
in ranking footer; sum of *all* current block counts + unattributed = clicks
(top 20 alone not necessarily full). Shares use all block clicks.

### Overview response

```ts
type OverviewAnalyticsOut = {
  range: ReportRange; total_links: number; active_links: number;
  disabled_links: number; total_clicks: number; bio_page_views: number;
  today_clicks: number; yesterday_clicks: number; daily: LinkDaily[];
  top_links: RankedLinkOut[]; deep_link: DeepLinkAnalytics;
  include_bots: boolean; known_bot_clicks: number; bot_clicks_excluded: number;
  definitions: Record<string, string>;
};
```

Current inventory (all active and disabled; not date-filtered). Clicks/bio
views/top 3/funnel use last 30 days including today excluding known bots;
daily array last seven days only, not expected to sum to 30-day total.
Today's data incomplete. If yesterday zero, percentage change undefined;
use absolute change and no percent or new-activity label.

### Map into current React components

| Current UI model | Smart-link/campaign reports | Bio report |
| --- | --- | --- |
| primary | total_clicks | page_views |
| secondary | deep_link.eligible | block_clicks |
| daily.primary | daily[].clicks | daily[].page_views |
| daily.secondary | daily[].app_routing_attempts | daily[].block_clicks |
| knownBots | known_bot_clicks | known_bot_views |
| web | deep_link.direct_web_redirects | not applicable |
| androidIntent / iosInterstitial | deep_link.android_intent / ios_interstitial | not applicable |
| sources, referrers, devices, countries | source_apps/referrers/devices.device_type/countries → label & value=clicks | same fields → value=views |
| items | top_links, label title ?? short_code; selected link fallback | top_blocks, label title ?? type |
| engagement rate | not applicable | engagement_rate (nullable) |
| block click share | not applicable | share_percent |

`AnalyticsPage.tsx` and `AnalyticsTrend.tsx`: keep `getExampleAnalytics`
behind example-mode only. Replace live entity lists with actual paginated link
list/campaign list. Convert selected entity string to validated numeric ID;
reset selection on scope change; request key includes owner, scope, entity,
range and bot toggle. Don't display stale results under a new filter label.
Adapt the shared chart series to `{date,primary,secondary}` and retain the
accessible daily-values table. OverviewPage.tsx cards map directly to
total_links, total_clicks and bio_page_views. Link editor uses actual
short_url and status. Invalidate reporting after resource mutations, and
refresh on demand/focus (not every render); analytics data can lag.
CSV live export remains disabled until AN-03; never pass sample CSV as live.

## 8. Public bio renderer and redirect surface (FE-05)

These routes are public, NOT the authenticated resource bridge:

| Method | Backend path | Response |
| --- | --- | --- |
| GET | `/api/v1/public/bio/{username}` | PublicBioOut, 200 or generic 404 |
| POST | `/api/v1/public/bio/{username}/page-view` | empty body, 204 |
| POST | `/api/v1/public/bio/{username}/block-click` | `{"block_id":12}`, 204 |
| POST | `/api/v1/events/beacon` | `{"code":"abc123","action":"interstitial_tap"|"web_fallback"}`, 204 |
| GET / HEAD | `/{short_code}` | 302 web/intent redirect or 200 HTML crawler/interstitial; generic 404/503 |

```ts
type PublicBioOut = {
  username: string; display_name: string | null; bio: string | null;
  avatar_url: string | null; social_icons: SocialIcon[];
  seo_title: string | null; seo_description: string | null;
  theme: { preset: string; background: Record<string, unknown>; text: string;
           accent: string; button: Record<string, unknown>; font: string;
           css_variables: Record<string, string> };
  blocks: { id: number; type: BlockType; title: string | null;
            href: string | null; payload: Record<string, unknown> }[];
  show_badge: boolean;
};
```

React route `/@username` must be added to App's navigation/hosting; do not
make it a protected dashboard route. Render public blocks in response order,
apply CSS vars locally, use href resolved by backend for smart links.
Use safe HTTP(S) links, validated media and accessible text/alt; no arbitrary
HTML or unsanitized embed. Public API returns published only; unclaimed/draft
404 with claim CTA. Page cache header `public,max-age=0,s-maxage=60,
stale-while-revalidate=300`; published changes may take time at cache.
Public bio JSON fetch is not a page-view event. For SSR/no-JS and OG/social
crawler requirements in the product specs, add a proper public rendering
server/prerender path; SPA-only fetch does not satisfy those gates.

After page actually visible, send one page-view POST per real page visit,
avoid double firing under React StrictMode and don't emit from editor/sample
preview. On public block interaction, send one block-click beacon with
actual numeric block ID; don't block navigation or retry/double count.
Use `fetch(..., {method:"POST", keepalive:true, credentials:"omit"})`,
JSON Content-Type + body for block click, no body for view. Configure
BIO_EVENT_ORIGINS for direct cross-origin POSTs; for same-origin proxy,
preserve appropriate Referer/User-Agent/origin policy, don't spoof geo.
The API derives source fields from request; don't send raw UA/IP,
fabricated country, visitor IDs or client timestamps. Bio beacons share
60 per minute process-local visitor allowance (429 Retry-After 60).
Unknown/unpublished/missing block also responds 204 intentionally; a
successful beacon response doesn't guarantee persistence. Don't retry as
critical. Link click after smart-link block click is a separate event;
never add them as unique users.

Smart-link redirect and interstitial remain **FastAPI only**. Use returned
short_url for normal navigation; don't use fetch to resolve redirects (would
count unwanted clicks) or reproduce the engine in React. HEAD does not count.
`?no_dl=1` forces web fallback; other query parameters can forward to
destination. Public deep-link beacon is used by backend interstitial only;
dashboard must never synthesize funnel events. Crawlers receive HTML metadata.
No confirmed app-open success tracking.

## 9. Remaining gaps / don't promise unsupported functionality

- Live CSV export AN-03, retention AN-04 (do not promise automated expiry yet).
- Per-account reporting rate limit and quota enforcement, shared rate limiting,
  idempotency keys, normalized global errors, account settings persistence,
  account deletion/export, billing, QR codes, custom domains, media uploads.
- No bulk link assignment, no alias edit, no public API for checking alias
  availability, no per-campaign detail/filter/sort routes beyond listed APIs.
- Next.js-era public SSR/metadata/documentation must be adapted to actual React
  architecture. Current app public renderer isn't wired.
- Browser auth/session tests, HTTP integration against guarded DB, load tests
  and real phone routing verification remain distinct from SQL smoke evidence.

## 10. Frontend implementation acceptance checklist

- [ ] FE-01: Existing Google/magic-link flows work; BFF allows only known routes,
  validates origin/session, returns 204 intact, resource JWT stays server-only.
- [ ] FE-02: Create link → refresh persists → copy short URL → open as visitor →
  disabled/deleted routes fail as expected → restore disabled. Validate 409/422.
- [ ] FE-03: Create/edit/delete campaign; assign/move/ungroup existing persisted
  links; verify atomic rollback. Cross-account guessed ID yields 404.
- [ ] FE-04: Unclaimed → claim draft → edit fields → create every allowed block
  type including smart-link reference → reorder/hide/delete → publish. Handle
  username race, plan restriction, 50-block and payload validation.
- [ ] FE-05: Public page reads only published data, uses correct href/theme,
  no credentials; proper 404, mobile/keyboard support; view once and click once.
  Verify public SSR/OG separately if implemented.
- [ ] FE-06: Compare live charts/cards/tables to API fixture truth with 7/30/90
  dates and both bot modes, empty/unclaimed state, multi-click CTR over100,
  null estimate/no views, unknown/Other, campaign moves and consistency.
- [ ] Every screen: loading/empty/error/401/403/409/422/503 states; stale request
  cancellation; access-key/session cache isolation; no illustrative data
  outside opt-in example mode; no fake live CSV or user tracking.
- [ ] Run `pnpm build`, `pnpm lint`, identity service tests and add frontend
  tests for bridge allowlist/auth/origin, adapters and screen interactions.
  Mock network at client boundary; perform actual smoke flows on the dev DB.
  Never point destructive backend fixtures at the live DB.

Recommended first integration: FE-01 + links list read, then create/mutate,
then campaigns and bio persistence, then overview/report adapters. Build
each as a small verified slice; don't wire all pages in one untested change.
