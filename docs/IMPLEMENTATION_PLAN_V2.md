# LinkPulse — Implementation Plan v2 (Agent-Executable)

**Version:** 1.0 · **Date:** November 22, 2026 · **Owner:** Shahil

This is the master build plan for the three-pillar product ([PRODUCT_VISION.md](PRODUCT_VISION.md)). It extends — never replaces — the gates in [ROADMAP.md](ROADMAP.md): every phase here maps onto the existing M0–M7 milestones, and the same definition-of-done applies (ROADMAP §9).

---

## 1. How an agent executes this plan

1. Read [AGENTS.md](../AGENTS.md) first (rules, stack, safety).
2. Pick the next task whose **Depends-on** tasks are all `done`.
3. Follow the project workflow: **Understand → Design → Acceptance criteria → Implement → Test → Review → Document** (project_rule_doc_linkpluse.md).
4. A task is done only when every acceptance bullet is demonstrably true (tests, migration output, screenshots, device-matrix notes) and docs are updated.
5. Never widen scope inside a task. Found something missing? Record it in DECISIONS.md and stop.

## 2. Phase map

```text
P0 Foundation & test safety          (existing M0)
 └► P1 Core link engine hardening    (existing M1)
     └► P2 Auth & ownership          (existing M2)
         └► P3 Deep-Link Engine v1   ★ new — the differentiator
             └► P4 Bio Pages MVP     ★ new — pillar 2
                 └► P5 Analytics expansion ★ new — pillar 3
                     └► P6 Dashboard + marketing + launch readiness (M4–M7)
                         └► P7 Post-launch fast-follows
```

P3 is placed before campaigns/report polish because deep-link routing is the product's reason to exist; campaign APIs (FR-07/10) continue in parallel inside P5. Nothing here weakens a security/privacy gate from PRD v1.1.

## 3. Phase P0 — Foundation & test safety (unchanged, from ROADMAP M0)

Execute T-001…T-009 in ROADMAP §6 exactly as written. **Gate P0 = ROADMAP G0.**

## 4. Phase P1 — Core link engine hardening (from ROADMAP M1)

Collision retry, trusted origin, URL validation policy, migration checks, CI. **Gate P1 = ROADMAP G1.** No v2 additions.

> **Status: implemented November 23, 2026.** Delivered: bounded collision retry with a savepoint-protected insert; trusted origin via `PUBLIC_BASE_URL` (D-14); destination and alias policies in `app/validation.py` (D-15); redirect failure contract with a controlled 503 and non-counted HEAD requests (D-17); privacy-safe event schema in migration `20261123_02` (D-16); migration-chain test schema (D-18); CI workflow with a migration rehearsal. Evidence: 90 passing tests, upgrade/downgrade/upgrade rehearsal on the guarded database. Remaining P1 items for the G1 gate: a concurrency test for simultaneous alias claims, and review of the `/health/db` direct-engine path.

## 5. Phase P2 — Auth & ownership (from ROADMAP M2 + schema revs 02–03)

**Gate P2 = ROADMAP G2.** Adds the v2 columns on `short_links` (title, status, deep_link_enabled, og_* — DATABASE_SCHEMA.md §3 rev 03) so P3 does not need a schema change on the hot path.

> **Status: implemented November 23, 2026.**
> Better Auth in the web application is the identity provider; the API verifies its JWTs against the JWKS endpoint and owns the resources (D-22). Delivered: `app/auth` with a caching key set, a strict token verifier and a fail-closed dependency; the `users` table and the owner reference on links (migration `20261123_04`); owner scoped creation, listing, reading and analytics with a non-disclosing 404; a verified address is required before a link can be created; the web application with sign up, email verification, sign in, password recovery, a dashboard and a bearer token bridge. Evidence: 191 passing tests including the two creator isolation checks, and an end to end run against the real services.
> Still open: the owner policy for the links that existed before accounts did (they stay ownerless and are not listed for anyone), and the real email provider.

## 6. Phase P3 — Deep-Link Engine v1 ★

**Goal:** every smart-link tap on mobile attempts to open the native destination app; bots get OG HTML; desktops get a plain 302; all honestly measured.

> **Status: implemented November 23, 2026, except the manual device matrix.**
> Delivered: client classification with 40+ user agent fixtures (DL-01); a data driven adapter registry with per-target derivations and the Instagram shortcode conversion (DL-02); the Android intent redirect (DL-03); the iOS interstitial, verified under 50 KB with a restrictive content security policy (DL-04); crawler handling with Open Graph metadata (DL-05); the beacon endpoint, the funnel action model and the rate limiter (DL-06). Evidence: 176 passing tests, and an upgrade, downgrade and upgrade rehearsal of the three migration revisions.
> Still open: **DL-07**, the device test matrix. It needs real devices and a human, so the adapters ship enabled for the long established schemes while Facebook stays disabled. The matrix must be run and recorded before public launch.

### TASK-DL-01 — Client classification module
- **Depends-on:** P1. **Files:** `app/deeplink/__init__.py`, `app/deeplink/detect.py`, `tests/test_deeplink_detect.py`
- Implement pure UA classification (`ClientContext` per DEEP_LINKING_ENGINE.md §6): os, is_mobile, is_in_app_webview, source_app, is_bot, device_type.
- **Accept:** ≥40 fixture UAs classified correctly (10 in-app webviews, 8 crawlers, desktop browsers, iOS Safari, Android Chrome); module has zero I/O; raw UA never returned.

### TASK-DL-02 — Platform adapter registry + destination classifier
- **Depends-on:** DL-01. **Files:** `app/deeplink/registry.py`, `app/deeplink/adapters.json`, `app/deeplink/classify.py`, `tests/test_deeplink_classify.py`
- Adapter schema + v1 adapters (§3.1) with `enabled=false` for TikTok/Facebook/X until device-tested; Instagram shortcode→media-ID function (§3.2).
- **Accept:** 30+ destination URLs match the right adapter and extract IDs; non-matches fall through to None; shortcode conversion unit-tested both directions on known pairs.

### TASK-DL-03 — Android intent redirect
- **Depends-on:** DL-02. **Files:** `app/deeplink/respond.py`, redirect route, `tests/test_redirect_deeplink.py`
- Android + recognized platform + `deep_link_enabled` → 302 to constructed `intent://` URL with encoded fallback + UTM passthrough.
- **Accept:** intent string format verified byte-exact on fixtures; fallback URL encoding correct; toggle off / unknown platform → plain 302; event recorded with `deep_link_action=android_intent`.

### TASK-DL-04 — iOS interstitial page
- **Depends-on:** DL-02. **Files:** `app/deeplink/templates/interstitial.html.py` (inline template, auto-escaped), route, `tests/test_interstitial.py`
- Serve §5 page: scheme attempt, visibility-cancel fallback, manual buttons, `?no_dl=1` loop guard, design tokens from DESIGN_PLAN.md §4.
- **Accept:** response <50 KB; no external requests in HTML; all injected values escaped; `no_dl=1` → plain 302; event `ios_interstitial`.

### TASK-DL-05 — Crawler/OG handling
- **Depends-on:** DL-01. **Files:** `app/deeplink/respond.py`, OG template, tests
- Bots receive OG/Twitter meta HTML using link og_* fields with host-derived defaults; `is_bot=true` event.
- **Accept:** fixture crawler UAs never receive redirects or interstitials; OG fields escaped; default card used when og_image NULL.

### TASK-DL-06 — Beacon endpoint + deep-link funnel fields
- **Depends-on:** DL-04. **Files:** beacon route, schema migration (click_events v2 columns = rev 04), `tests/test_beacon.py`
- `POST /api/v1/events/beacon` `{code, action}` allow-listed, rate-limited, 204; stores `interstitial_tap`/`web_fallback` events.
- **Accept:** unknown code/action → 204 with no row (non-disclosing); rate limit returns 429; events appear in analytics queries with correct action labels.

### TASK-DL-07 — Device test matrix + adapter enabling
- **Depends-on:** DL-03, DL-04, DL-05. **Manual.**
- Run DEEP_LINKING_ENGINE.md §11 matrix for YouTube + Instagram first; record results; flip `enabled=true` only for green adapters.
- **Accept:** evidence table (device × source-app × app-installed) attached to milestone; adapters without evidence stay disabled.

**Gate P3:** On a real Android phone, a YouTube link tapped inside Instagram's in-app browser opens the YouTube app; on iPhone the interstitial shows and the manual button opens the app; a WhatsApp link preview still renders the OG card. All events visible in analytics with correct classifications.

## 7. Phase P4 — Bio Pages MVP ★

**Goal:** creator claims `/@username`, builds a themed page from blocks, publishes; public SSR page renders fast and records views/clicks.

> **Status: BIO-01, BIO-02, BIO-03 and BIO-04 implemented November 24–26, 2026.** Delivered: migration `20261123_05` creating `bio_profiles`, `bio_blocks` and `bio_page_events` with a case-insensitive unique username (D-23); `PUT`/`GET /api/v1/bio/profile` and `GET /api/v1/bio/username-available`, all owner scoped, with verified-account gating, per-field save semantics (D-24) and the same URL policy as smart links for avatars and social icons; the full blocks API with per-type validation, append/reorder/delete under a page row lock, a dense order invariant, and database-enforced block rules (D-25); the theme engine with the ten DESIGN_PLAN presets as data, plan gating and a resolved-theme AA contrast gate, the public `GET /api/v1/bio/themes` gallery, a JSON Schema exported to `schemas/bio-theme.schema.json` and a zod mirror that reads its enums from that document (D-26); the public read endpoint `GET /api/v1/public/bio/{username}` and the two visitor beacons (`page-view` and `block-click`) that record parsed UA facts with bot exclusion (D-28), plus a small CORS allowlist driven by `BIO_EVENT_ORIGINS` so the web-origin page can beacon the API; the SSR renderer at `web/src/app/u/[username]/page.tsx` with `/@username` middleware rewrite, `BlockRenderer` for every block type, CSS-variable theming from the resolved theme, a branded 404 with claim CTA, and a privacy-friendly click-to-play video facade. Evidence: 315 Python tests, a manual dev-server render of a 7-block `sunset-pop` page at `/@demo_creator` that works with scripts disabled, returns correct OG/Twitter meta, lowercases names with a 301, records `page_view` and `block_click` rows with device/source-app parsing, and passes a CORS preflight; `pnpm typecheck` clean. Still open in this phase: BIO-05 editor UI.

### TASK-BIO-01 — Schema + profile API
- **Depends-on:** P2. **Files:** alembic rev 05, `app/models.py`, `app/routes_bio.py`, `app/schemas_bio.py`, tests
- `bio_profiles` + `bio_blocks` tables; `PUT /bio/profile` (create-or-update, transactional username claim), `GET /bio/username-available`, `GET /bio/profile`.
- **Accept:** concurrent username claims → one 201, one 409; reserved usernames rejected; cross-owner access → 404; migration upgrade/downgrade clean on isolated DB.

### TASK-BIO-02 — Blocks API
- **Depends-on:** BIO-01. **Files:** same module, tests
- Block CRUD + transactional reorder; type/payload validation per BIO_PAGES.md §2.2; URL policy enforcement.
- **Accept:** ≤50 blocks enforced; reorder leaves dense ordering under concurrent edits; deleting a referenced smart link nulls `short_link_id` and block auto-hides.

### TASK-BIO-03 — Theme engine + preset registry
- **Depends-on:** none (parallel with BIO-01). **Files:** `app/themes.py` (registry + validator), shared `packages/theme-schema` (zod mirror) in web app
- 10 presets from DESIGN_PLAN.md §5 as data; Pydantic + zod validators from one JSON schema; contrast check util.
- **Accept:** all 10 presets pass AA contrast test automatically; invalid override → 422 with field errors; free-plan override attempt → 403.

### TASK-BIO-04 — Public page (Next.js `u/[username]`)
- **Depends-on:** BIO-01, BIO-03. **Files:** web `app/u/[username]/*`, `components/bio/*`
- SSR renderer, BlockRenderer per type, CSS-variable theming, OG meta, branded 404, block-click beacon.
- **Accept:** renders without client JS (except video facade); LCP < 2.5 s on throttled profile; unknown user → 404 with claim CTA; page_view and block_click events recorded with bot exclusion.

### TASK-BIO-05 — Bio editor UI
- **Depends-on:** BIO-02, BIO-04. **Files:** web `app/(dashboard)/bio/editor/*`
- 3-pane editor, dnd-kit reorder (+keyboard alternative), live iframe preview, theme picker with contrast guard, dirty-save bar, publish toggle, username claim flow.
- **Accept:** FR-11-style journey — creator publishes a 5-block themed page in <2 minutes with zero API tools; save race (two tabs) → stale version returns 409, with a reload action and local edits retained until the creator discards them.

**Gate P4:** A new creator claims a username, adds 5 blocks across 3 types, applies Sunset Pop, publishes, and the page renders correctly on a phone; views and block clicks appear in `/bio/analytics`.

## 8. Phase P5 — Analytics expansion ★ (with campaigns/report APIs from M3)

### TASK-AN-01 — Event pipeline upgrade
- **Depends-on:** DL-06, BIO-04. Migrate redirect + bio handlers to write the full v2 event shape (ANALYTICS_SPEC §2) with sanitized referrer and parsed fields.
- **Accept:** raw UA/IP nowhere in DB; country populated only from infra header; fixture consistency (total = daily sum = bucket sums) proven.

### TASK-AN-02 — Analytics query layer + endpoints
- **Depends-on:** AN-01. `/links/{id}/analytics`, `/analytics/overview`, `/bio/analytics`, campaign report (FR-09/10) with the `AnalyticsOut` contract and definitions block.
- **Accept:** zero-filled daily series; Asia/Kolkata half-open boundaries tested at midnight edge; top-N breakdowns bounded; 5s statement timeout enforced.

- **Slice checkpoints:** AN-02a per-link report (previous session evidence); AN-02b all-links + overview and AN-02c single/all-campaign reports implemented and passed live PostgreSQL empty/populated SQL smoke checks (guarded HTTP/auth integration gate pending); AN-02d bio report implemented and passed live populated PostgreSQL SQL smoke checks (guarded HTTP/auth integration pending). AN-03 campaign CSV backend endpoints are implemented. Dashboard download integration remains open. See `BACKEND_STATUS.md` for current verification and UI coverage.

### TASK-AN-03 — CSV export v2
- **Depends-on:** AN-02. Columns + header metadata per ANALYTICS_SPEC §5; formula-injection protection.
- **Accept:** CSV values match API under identical filters (FR-10); injected-formula fixtures neutralized.

### TASK-AN-04 — Retention job
- **Depends-on:** AN-01. Bounded, idempotent 90-day deletion for both event tables; observable (counts logged).
- **Accept:** rerun-safe; batch cap honored; fixture events beyond window removed, nothing newer touched.

**Gate P5:** Dashboard shows source-app and deep-link funnel charts that match fixture truth; export matches UI; retention job proven on synthetic aged data.

## 9. Phase P6 — Dashboard, marketing site & launch readiness

Continue per FRONTEND_PLAN.md §10 and ROADMAP M4–M7 unchanged: dashboard build-out, landing/pricing/FAQ (DESIGN_PLAN.md §7), feedback intake (FR-16), staging, load/capacity evidence, 7-day observation, go/no-go. **New for v2:** device-matrix results and adapter list published in the FAQ ("why did my link open in the browser?").

## 10. Phase P7 — Post-launch fast-follows (priority order, each its own mini-PRD)

1. QR codes per link/bio page. 2. Custom domains. 3. Billing automation (₹199/₹499). 4. Avatar/media uploads + CDN. 5. Dynamic OG images. 6. `deep_link_rules` DB table + admin UI. 7. Deferred deep linking research. 8. Teams/workspaces (only with measured demand).

## 11. Standing risk register (v2 additions)

| Risk | Mitigation |
| --- | --- |
| Third-party apps change URL schemes silently | Config-driven adapters; device-matrix re-run monthly; adapters ship disabled until verified |
| Apple further restricts WebView breakouts | Honest FAQ + manual-button fallback is always present; never promise silent iOS opens |
| Short domain reputation damage via abusive deep links | FR-12 policy + verified signup + suspension tooling before public links |
| Interstitial becomes an attack vector (XSS on short domain) | Auto-escaped template, registry-only values, CSP `default-src 'none'` on interstitial |
| Geo header absent on chosen host | country shows "unknown"; documented, no fallback to IP storage |
