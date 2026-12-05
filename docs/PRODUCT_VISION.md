# LinkPulse — Product Vision v2.0

**Version:** 2.0 · **Date:** November 22, 2026 · **Owner:** Shahil · **Status:** Approved direction; supersedes the "link-in-bio is outside MVP" line in [PRD v1.1](PRD.md). All other PRD v1.1 engineering gates still apply.

> **Scope-change note:** PRD v1.1 §6 listed "link-in-bio pages" and "QR generation" as outside MVP. The owner has re-scoped the product on November 22, 2026 around three pillars (below). Deep-link routing becomes a **core differentiator**, bio pages become a **launch pillar**. See [IMPLEMENTATION_PLAN_V2.md](IMPLEMENTATION_PLAN_V2.md) for the revised phase plan and the mapping to the existing M0–M7 gates.

---

## 1. One-liner

**LinkPulse is the smart link platform for creators: short links that open inside the right app, one beautiful page for everything they share, and analytics they actually understand.**

## 2. The problem (validated by everyday creator experience)

### 2.1 The in-app browser trap (the core problem to solve)

When a creator shares a link inside Instagram, WhatsApp, Telegram, Facebook, TikTok, or X, tapping it **does not open the destination app** — even when the follower has that app installed. Instead:

1. The link opens inside the **source app's sandboxed WebView** (in-app browser).
2. Inside the WebView, the follower is **not logged in** to the destination service.
3. They cannot like, comment, follow, subscribe, or buy without friction. Most bounce.

**Example:** A creator shares a YouTube video link in an Instagram DM. The follower taps it → the video plays inside Instagram's in-app browser, logged out, no subscribe button working properly, comments unavailable. Conversion dies.

**This is the problem LinkPulse solves.** A LinkPulse smart link detects the visitor's device, OS, and browser context, and routes them into the **native destination app** when it is installed (YouTube app, Instagram app, Spotify app…), falling back gracefully to the web when it is not.

### 2.2 Scattered identity

Creators publish on 4–6 platforms but get **one link slot** per bio. They need one page that holds everything — with a look that matches their brand.

### 2.3 Blind creators

Creators cannot answer basic questions: Which platform sends me the most taps? Do my links open in the app or a broken webview? Which bio button gets clicked? Existing tools either over-charge or bury this in enterprise dashboards.

## 3. The three product pillars

| Pillar | What it is | Why creators pay attention |
| --- | --- | --- |
| **P1 — Smart Links** | Short URLs (`lnkpls.me/abc123` or custom alias) with a **deep-link routing engine** that opens the destination in the native app when possible, web otherwise. Per-link toggle, custom aliases, link previews that unfurl correctly in chats. | "My links finally open the actual app. My subscribers/follows stopped leaking." |
| **P2 — Bio Pages** | One public page (`lnkpls.me/@username` or `linkpulse.bio/username`) hosting all creator links/blocks with **multiple design themes**, drag-ordered blocks, avatar, social icons, SEO/OG tags. | "My Linktree replacement, prettier, and it opens apps too." |
| **P3 — Analytics** | Per-link and per-page recorded-click analytics: totals, daily series, referrer, device/OS/browser, **source app** (which app the tap came from), **deep-link outcome** (opened-in-app estimate vs web fallback), country. CSV export. | "I can finally show a brand which posts actually sent traffic." |

The differentiator is the combination: **Linktree does not route into apps; deep-link tools (OpenInApp, URLgenius) don't give you a themed bio page and campaign analytics.** LinkPulse bundles all three at creator-friendly, India-first pricing.

## 4. Target customer (unchanged, sharpened)

Adult, India-based individual creator on Instagram/YouTube/Telegram/WhatsApp doing affiliate promotions, sponsored collabs, or audience growth. Micro-creator first; agencies and enterprises remain out of scope. See PRD §3.

## 5. Competitive landscape

| Competitor | Short links | Deep-link into apps | Bio pages | Creator analytics | Gap LinkPulse exploits |
| --- | --- | --- | --- | --- | --- |
| Linktree | basic | **no** | strong | basic | No app-routing; expensive tiers |
| Bitly | strong | no | weak | strong | Enterprise-priced, no bio product |
| OpenInApp | yes | **yes** | yes (basic) | basic | Single-purpose UX; weak themes; not campaign/report oriented |
| URLgenius | yes | yes | no | basic | Enterprise pricing, no bio pages |
| Beacons / Koji | basic | no | strong | basic | No deep-link engine |

**Positioning:** "The app-opening Linktree, priced for Indian creators."

## 6. Product scope

### In scope (v2 product)

- Self-service verified accounts, owner-only access (PRD FR-01/02 — unchanged).
- Smart short links: CRUD, aliases, activate/deactivate/delete, campaigns, **deep-link routing toggle per link**, custom OG preview metadata, UTM passthrough.
- Smart redirect service: UA/context detection, platform adapters, interstitial fallback page, bot/crawler handling, UTM + query passthrough.
- Bio pages: one profile per account (MVP), block-based editor (link, header, text, image, video embed, social icons, divider), preset themes + limited customization, public SSR page.
- Analytics: link clicks, page views, block clicks, device/OS/browser, source app, country (coarse), deep-link outcome, daily series, CSV export.
- Operational gates from PRD v1.1: abuse limits, privacy minimization, retention, backups, launch checklist. **Unchanged.**

### Out of scope (v2)

Teams/workspaces, API keys/public developer platform, billing automation (manual plan upgrades acceptable at first), affiliate-network integrations, sales/conversion attribution, unique-person tracking, fingerprinting, native mobile apps, deferred deep linking (install-then-open), A/B testing, AI insights, custom domains **(post-launch fast-follow)**, QR codes **(post-launch fast-follow)**.

## 7. Success metrics (extends PRD §11)

| Metric | Target hypothesis |
| --- | --- |
| Smart-link activation | ≥50% of activated creators enable deep-link routing on at least one link |
| Deep-link success rate | ≥60% of eligible mobile taps resolve to a native-app open attempt that does not fall back to web (measured estimate, honestly labeled) |
| Bio page adoption | ≥35% of activated creators publish a bio page within 14 days |
| Reporting value | ≥20% of activated creators export a report within 30 days (unchanged) |

## 8. Monetization (hypotheses, unchanged price points)

- **Free:** 20 smart links, 1 bio page, 4 preset themes, 30-day analytics retention.
- **₹199/mo Creator:** unlimited links, all themes + customization, 90-day analytics, deep-link stats, CSV export, remove LinkPulse badge.
- **₹499/mo Pro (exploratory):** custom domain, QR codes, priority support.
Validate after usage (PRD §12). Billing automation is post-launch.

## 9. Key product decisions made today

| # | Decision | Rationale |
| --- | --- | --- |
| D-2.1 | Deep-link routing is a **per-link toggle**, ON by default for recognized platforms | Some destinations (landing pages, shops) convert better on web |
| D-2.2 | Interstitial page is **auto-attempt with visible fallback**, not a forced landing page | Speed matters; interstitial must be <50 KB and attempt the app open immediately |
| D-2.3 | Bio pages live on the **short domain** at `/@username` (plus optional dedicated bio host later) | One domain to protect for reputation; fewer DNS moving parts at launch |
| D-2.4 | Crawlers/bots get **OG meta HTML, never deep links** | Link unfurling in WhatsApp/iMessage/Instagram must keep working |
| D-2.5 | Analytics stores **parsed** device/OS/browser, never raw UA or IP | PRD NFR-01 privacy minimization — now enforced at schema level |
| D-2.6 | Deep-link platform rules are **config-driven (versioned registry)**, updatable without a schema migration | App URL schemes change without notice; we must ship rule updates fast |

## 10. Open decisions (record in DECISIONS.md)

1. Final short domain purchase (`lnkpls.me`, `lnkp.in`, or similar) — needed before public links exist.
2. Bio page canonical host: path on short domain (`/@user`) vs dedicated host. D-2.3 is the default.
3. Interstitial branding level on free tier (badge size/copy).
4. Whether deep-link routing defaults ON for **all** links or only recognized platforms (default: recognized platforms only).
