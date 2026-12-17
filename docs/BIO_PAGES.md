# LinkPulse — Bio Pages (Link-in-Bio) Specification

**Version:** 1.0 · **Date:** November 22, 2026 · **Status:** Design for implementation.

Related: [Product vision](PRODUCT_VISION.md), [Frontend plan](FRONTEND_PLAN.md), [Design plan](DESIGN_PLAN.md), [Analytics spec](ANALYTICS_SPEC.md), [Database schema](DATABASE_SCHEMA.md).

---

## 1. Concept

Every creator gets one public page — `lnkpls.me/@username` — that holds everything they share: links, socials, videos, text. Blocks are drag-ordered, the look is theme-driven, and every block click feeds P3 analytics. Bio page blocks can point at LinkPulse smart links, inheriting the deep-link engine for free.

## 2. Page model

### 2.1 Profile (one per account in v2)

| Field | Rules |
| --- | --- |
| `username` | 3–30 chars, `a-z 0-9 _ .`, lowercase-normalized, globally unique, reserved-word list (same list as link aliases + `api`, `app`, `admin`, `u`, `r`, `health`, `api`, `pricing`, `login`, `signup`) |
| `display_name` | ≤60 chars |
| `bio` | ≤160 chars, plain text, URLs auto-linked and escaped |
| `avatar_url` | Uploaded image (post-launch: CDN); v1 may use a hosted placeholder/gravatar-style initial block |
| `social_icons` | Up to 8: `{platform, url}` from a fixed platform enum (instagram, youtube, tiktok, x, facebook, spotify, telegram, whatsapp, email, website) |
| `theme` | Preset ID + optional overrides JSON (paid tiers) |
| `seo_title` / `seo_description` | Optional overrides; defaults from display name + bio |
| `status` | `draft` (not public) / `published` |

### 2.2 Blocks

| Type | Payload | Notes |
| --- | --- | --- |
| `link` | `{title, url, thumbnail?, style: normal|featured}` | Core block. Featured = larger card. |
| `smart_link_ref` | `{short_link_id}` | References a LinkPulse smart link → deep-link routing + unified analytics |
| `header` | `{text}` | Section heading between link groups |
| `text` | `{text}` | ≤300 chars plain text |
| `image` | `{image_url, alt, link_url?}` | Post-MVP if storage is not ready |
| `video_embed` | `{provider: youtube|instagram|tiktok, video_url}` | Renders privacy-friendly click-to-play facade (no third-party JS until tapped) |
| `social_icons` | (uses profile-level icons) | Placeable once |
| `divider` | `{}` | Visual spacing |

Constraints: ≤50 blocks per page, ordering via explicit `sort_order`, soft `is_visible` toggle, title ≤120 chars. All block URLs validated with the same policy as smart links (FR-12).

## 3. Theme system

### 3.1 Theme schema (stored as JSON, validated by Pydantic + zod on the client)

```json
{
  "preset": "midnight",
  "overrides": {
    "background": {"type": "gradient", "from": "#0f172a", "to": "#312e81"},
    "button": {"style": "filled", "radius": "full", "shadow": "soft"},
    "colors": {"bg": null, "button_bg": null, "button_text": null, "text": null, "accent": null},
    "font": "inter",
    "show_badge": true
  }
}
```

- `background.type`: `solid | gradient | image (paid) | animated (paid, CSS-only, respect prefers-reduced-motion)`
- `button.style`: `filled | outline | soft-shadow | hard-shadow | glass`
- `button.radius`: `none | sm | md | full`
- `font`: from a curated list of 6 (see DESIGN_PLAN.md); system-font fallbacks mandatory.
- `show_badge`: paid pages can opt in to the LinkPulse footer. Free pages always show it.

> **Applied in v1 (TASK-BIO-03).** The validator lives in `app/themes.py`; the API exports its contract to `schemas/bio-theme.schema.json`. `background.type` accepts `solid` and `gradient` only — `image` and `animated` are deferred (storage and a motion budget) and answer `422`. Overrides are a paid feature, and every resolved theme must clear WCAG AA 4.5:1 for body text and button labels or the save is refused.

### 3.2 Preset gallery (20 options, defined in code — see DESIGN_PLAN.md §5)

Free tier: 14 presets with preset tokens. Paid: all 20 presets, overrides, and custom colors.

### 3.3 Rendering contract

- Server-rendered (Next.js SSR/ISR) — public page must work with JS disabled except video facades.
- LCP < 2.5s on mid-tier Android over 4G; total page ≤ 300 KB excluding avatar.
- Theme values map 1:1 to CSS custom properties (`--lp-bg`, `--lp-btn-bg`, `--lp-btn-text`, `--lp-text`, `--lp-accent`, `--lp-radius`) — one stylesheet, infinite themes.
- Every theme must pass WCAG 2.2 AA contrast for body text and button text; editor warns when custom overrides break contrast.

## 4. Public URL & routing

- Canonical: `https://lnkpls.me/@{username}` — the `@` prefix cleanly separates the bio namespace from short codes without a reserved-word fight.
- The route file is `web/src/app/u/[username]/page.tsx`; `web/src/middleware.ts` rewrites `/@{username}` to `/u/{username}` internally, so the visitor still sees the canonical address. A non-lowercase handle gets a 301 redirect to the lowercase form first.
- Trailing behavior: `/@user` → 200; `/@User` → 301 to `/u/user` (URL preserved as `/@user` after rewrite); unknown user → branded 404 with "claim this name" CTA.
- OG/Twitter meta from profile fields; dynamic OG image is post-launch.
- The bio page is served by the Next.js public app (see FRONTEND_PLAN.md), not the FastAPI redirect service, so theming can be rich without slowing the redirect hot path.

## 5. Editor UX (dashboard)

- Left: block list with drag handles (dnd-kit), add-block palette, per-block visibility toggle and delete-with-confirm.
- Right (desktop) / bottom sheet (mobile): **live preview iframe** of the actual public renderer at a phone viewport, theme picker below it.
- All edits are explicit-save (Save bar appears on dirty state) — no surprise publishes. `draft` vs `published` status is visible at all times.
- Username claim flow: availability check as-you-type (debounced), claim is transactional against the unique constraint; 409 on race.
- Empty state: template "starter page" (avatar, name, 3 suggested blocks) so first publish takes <2 minutes.

## 6. Analytics integration

Two event types (see ANALYTICS_SPEC.md):

- `page_view` — one per eligible painted page, sent by a tiny client beacon. The API parses the visitor's user agent, stores only parsed facts, and marks known crawlers as `is_bot`. Because the beacon runs on the client, a crawler that does not execute scripts is naturally excluded from headline metrics.
- `block_click` — one per block tap, with `block_id`, block type, and destination host. Clicks on `smart_link_ref` blocks ALSO generate the normal link click event when the smart link resolves, giving the creator both page-level and link-level views.

The beacons are cross-origin `POST`s to the API. CORS is enabled only for the origins listed in `BIO_EVENT_ORIGINS`, only `POST` and `Content-Type`, and never credentials. The API's per-process rate limiter is reused here but must move to a shared store before multi-replica deployment.

## 7. Badge & branding

Free tier shows a small "Made with LinkPulse" footer (removable on paid). The `GET /api/v1/public/bio/{username}` payload includes `show_badge` computed from the owner's plan, so the footer never renders for paid creators. It must never obscure content, must be `<48px` tall, and must not affect theme contrast.

## 8. Acceptance highlights (full AC in IMPLEMENTATION_PLAN_V2.md tasks)

- Publishing a page with 5 blocks renders them in order with the selected theme, mobile and desktop.
- Username race: two concurrent claims → exactly one wins, loser gets a friendly 409.
- Deleting a smart link referenced by a `smart_link_ref` block → block auto-hides with an editor warning, public page never shows a dead button.
- Theme override that fails contrast check cannot be saved (client + server validation).
- Public page returns correct OG meta to crawlers and renders without JS except for the video facade and the analytics beacon.
- Unknown `/@username` → branded 404 with "Claim your name" CTA.
- The canonical public address is `/@username`; `/@User` 301s to the lowercase name; `u/[username]` is the internal renderer route.
