# LinkPulse — Design Plan

**Version:** 1.0 · **Date:** November 22, 2026 · **Status:** Direction for implementation. Final hex values may be tuned during build; token structure is fixed.

Related: [Frontend plan](FRONTEND_PLAN.md), [Bio pages](BIO_PAGES.md).

---

## 1. Brand direction

- **Personality:** energetic, trustworthy, creator-first. A tool that feels fast and modern, never enterprise-gray.
- **Name mark:** "LinkPulse" wordmark, pulse-wave dot over the "i" (▲~ motif). Logo must work at 16px favicon.
- **Voice:** plain, honest, encouraging. We say "recorded taps", not "impressions". We admit limits ("opens the app when the phone allows it").

## 2. Design tokens

### 2.1 Dashboard palette (light / dark)

| Token | Light | Dark | Use |
| --- | --- | --- | --- |
| `--bg` | `#FCF8F2` | `#2C2F34` | app background |
| `--surface` | `#FFFDF9` | `#373A40` | cards |
| `--border` | `#E8D9CB` | `#53565B` | hairlines |
| `--text` | `#2C2F34` | `#FCF8F2` | primary text |
| `--text-muted` | `#6E7076` | `#CBC3BA` | secondary text |
| `--primary` | `#F67748` | `#F67748` | coral brand/action |
| `--primary-text` | `#2C2F34` | `#2C2F34` | on primary |
| `--success` | `#149A66` | `#2FC98A` | deep-link success metrics |
| `--warning` | `#C77414` | `#F0A63C` | fallbacks/limits |
| `--danger` | `#D33A4B` | `#F26A7A` | destructive |
| `--brand-secondary` | `#F67748` | `#F67748` | Brand actions and highlights |
| `--brand-secondary-strong` | `#AF431C` | `#AF431C` | Focus outline on light surfaces |
| `--accent` | `#F67748` | `#F67748` | site-wide coral accent |

### 2.2 Typography

| Role | Family | Notes |
| --- | --- | --- |
| Display/brand | **Garnett** | preferred site-wide face; requires a licensed webfont file |
| UI/body | **Garnett** | local General Sans is the current fallback |
| Mono | **JetBrains Mono** | short codes, API fields |

Scale: 12 / 14 / 16 / 20 / 28 / 36 / 48, 1.25–1.35 line height. Minimum body 14px.

### 2.3 Shape & spacing

Radius scale `4 / 8 / 12 / 999`; spacing on 4px grid; dashboard max content width 1120px; cards 12px radius with 1px border (no heavy shadows in dark mode).

## 3. Dashboard layout

- Desktop: 240px icon+label sidebar (Overview, Links, Campaigns, Bio Page, Analytics→merged into pages, Settings), top bar with search + copy-short-link quick action + user menu.
- Mobile: bottom tab bar (Overview, Links, Bio, Settings); primary action is a persistent "+" FAB.
- Overview leads with **four stat cards**: Taps today, Taps yesterday, 7-day taps, Deep-link success estimate — then "Top links" and "Recent activity".
- Charts: coral primary series with muted neutral comparisons; every chart is paired with a data table toggle.

## 4. Interstitial page (redirect path)

The most-seen surface of the product — design it like a product, not an error page:

- Pure white/dark-auto background, centered destination app icon (generic platform glyph, not trademarked logo files), destination title, one primary button **"Open in {Platform} app"**, one quiet link **"Continue in browser"**.
- Auto-attempt happens on load (JS); the page is what users see while the OS prompt shows.
- ≤50 KB, inline everything, renders < 200 ms. Free-tier badge: 12px "by LinkPulse" bottom-center.
- `prefers-color-scheme` supported via CSS only.

## 5. Bio page preset themes

Each preset is a complete token set consumed by the CSS-variable theme engine (BIO_PAGES.md §3.3).

| # | Name | Background | Buttons | Mood |
| --- | --- | --- | --- | --- |
| 1 | **Midnight** | `#0F172A → #312E81` gradient | filled, white, full radius | default, premium dark |
| 2 | **Paper** | `#F7F5F0` solid | outline, `#14171F` text, md radius | minimal editorial |
| 3 | **Sunset Pop** | `#FF7A59 → #FF3D8A` gradient | glass, white text | bold lifestyle creators |
| 4 | **Mint Fresh** | `#E8FBF4` solid | filled `#0E9F6E`, full radius | clean wellness/deals |
| 5 | **Mono** | `#111111` solid | hard-shadow white on black | street/tech aesthetic |
| 6 | **Ocean** | `#0A2540 → #155E86` gradient | soft-shadow, `#7FE3FF` accents | calm professional |
| 7 | **Candy** | `#FFF0F6` solid | filled `#EC4FA0`, full radius | beauty/fashion |
| 8 | **Forest** | `#10231A` solid | outline `#9FE6B8` | earthy, sustainable brands |
| 9 | **Electric** | `#0B0D12` solid + neon grid pattern | filled `#C8F542`, black text | gaming/tech |
| 10 | **Royal** | `#1E1145 → #3B1D78` gradient | filled `#F5C542`, md radius | luxe, premium |
| 11 | **Clay Studio** | `#FFF1DB → #EDBB9F` gradient | soft shadow, terracotta, md radius | warm editorial |
| 12 | **Voltage** | `#191130` + grid | hard shadow, citron, square corners | bold creator |
| 13 | **Blue Hour** | `#141B44 → #315B9E` gradient | glass, sky blue, pill radius | dusk portfolio |
| 14 | **Lavender Haze** | `#F1EAFF → #FCE8F0` gradient | plum outline, pill radius | soft studio |
| 15 | **Prism Tide** | teal gradient and tidal contours | aqua glass, pill radius | fluid |
| 16 | **Afterlight** | violet gradient and colored halo | lavender, soft shadow | atmospheric |
| 17 | **Signal Print** | violet and angled stripes | pink, hard shadow, square corners | graphic |
| 18 | **Porcelain** | ivory | blue outline, md radius | editorial |
| 19 | **Juniper Press** | green with printed dots | pale green, sm radius | botanical |
| 20 | **Ember Room** | deep red gradient and amber halo | apricot, soft shadow | warm |

Free tier: Paper, Midnight, Mint Fresh, Mono, Clay Studio, Voltage, Blue Hour, Lavender Haze, Prism Tide, Afterlight, Signal Print, Porcelain, Juniper Press, and Ember Room. Contrast: every preset's text-on-bg and text-on-button pairs must score ≥ 4.5:1 (AA) — verify in the theme registry unit test.

## 6. Bio editor experience

- Live preview is the **actual public renderer in an iframe** at 390×844 — never a mock.
- Theme picker: swipeable preset cards showing the creator's real content in miniature.
- Microcopy examples: empty page → "Your page is empty. Add your first link — it takes 10 seconds."; publish → "Your page is live at lnkpls.me/@you".

## 7. Marketing site

- Visual direction: warm paper canvas (`#FCF8F2`), raised paper surfaces
  (`#FFFDF9`), charcoal ink (`#2C2F34`) and coral actions (`#F67748`),
  informed by the Slite reference while retaining LinkPulse's own content,
  logo, routing visuals and UI.
- Type: Garnett is preferred when a licensed webfont is supplied; until then
  the site falls back to local General Sans.
- Sections: creator-focused hero with an app-aware link preview, short-link
  routing, bio pages, recorded-tap analytics, privacy limits, pricing status
  and FAQ. Do not invent customer logos, metrics, testimonials or prices.
- India-first: INR pricing, UPI-friendly future note, creator examples in English + Hinglish-friendly tone.

## 8. Motion

150–200 ms ease-out; page transitions fade+4px rise; confetti on first published bio page (once, reduced-motion aware). No parallax, no scroll-jacking.

## 9. Asset production checklist (before launch)

- [ ] Logo SVG (light/dark), favicon set
- [ ] Default OG card image (1200×630)
- [ ] 10 preset thumbnails (600×400)
- [ ] Empty-state illustrations (3, duotone matching palette)
- [ ] Hero demo video/GIF (≤1.5 MB, muted, captioned)
