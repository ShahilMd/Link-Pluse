# LinkPulse — Frontend Implementation Plan (Next.js)

**Version:** 1.0 · **Date:** November 22, 2026 · **Status:** Design for implementation. Backend contracts come first (ARCHITECTURE.md §11: dashboard only after tested API contracts).

Related: [API spec](API_SPEC.md), [Bio pages](BIO_PAGES.md), [Design plan](DESIGN_PLAN.md).

---

## 1. Stack (fixed)

| Choice | Version | Why |
| --- | --- | --- |
| Next.js (App Router) | 15.x | SSR bio pages + dashboard in one codebase; Vercel or self-host |
| TypeScript | strict | contract safety with the FastAPI schemas |
| Tailwind CSS v4 + shadcn/ui | latest | velocity + accessible primitives |
| TanStack Query | 5.x | server-state caching, retries, optimistic reorder |
| react-hook-form + zod | latest | forms validated against the same shapes as the API |
| Recharts | 2.x | daily series + breakdown donuts (accessible tables behind every chart) |
| dnd-kit | latest | bio block drag reorder |
| next-themes | latest | dashboard dark mode |

No Redux, no CSS-in-JS runtime, no heavy UI suite. Keep the dashboard bundle < 250 KB first-load JS.

## 2. Two deployables, one repo

```
web/                      (Next.js app)
  app/
    (marketing)/          landing, pricing, faq — SSG
      page.tsx
      pricing/page.tsx
    (auth)/
      login/  signup/  verify-email/  forgot-password/  reset-password/
    (dashboard)/          requires session (middleware.ts)
      layout.tsx          sidebar + topbar shell
      overview/page.tsx
      links/
        page.tsx          list + create modal
        [id]/page.tsx     detail + analytics + settings
      campaigns/
        page.tsx  [id]/page.tsx
      bio/
        editor/page.tsx   block editor + live preview + themes
        analytics/page.tsx
      settings/page.tsx   profile, security, plan, danger zone
    u/[username]/         PUBLIC bio page — SSR + ISR(revalidate=60)
      page.tsx
      opengraph-image.tsx (post-launch: dynamic card)
    api/                  (only BFF proxy routes where cookies need
      [...]/route.ts       same-origin forwarding to FastAPI)
  components/  lib/  hooks/  styles/
```

- **Redirect service stays in FastAPI** on the short domain — the interstitial must be <50 KB with zero framework overhead (DEEP_LINKING_ENGINE.md §5). Next.js never touches `/{short_code}`.
- Public bio page `u/[username]` fetches from `GET /api/v1/public/bio/{username}` at request time (SSR) with ISR caching; cache is revalidated on editor save via a webhook/route call.

## 3. Auth flow (Better Auth in the web app, per API_SPEC §2 and D-22/D-27)

1. The forms call `authClient` (`signIn.email`, `signUp.email`, `signIn.social({provider: "google"})`). Better Auth sets its own `__Host-`-prefixed session cookie on this origin, so there is no CORS hop and no password-carrying BFF route.
2. `middleware.ts` guards `(dashboard)`: no session cookie → `/login?next=…`.
3. Server components read the session with `auth.api.getSession` and call the API with the JWT from `auth.api.getToken` (`lib/api.ts`).
4. The Google button is always rendered on sign in and sign up (D-32). `GOOGLE_CLIENT_ID`/`GOOGLE_CLIENT_SECRET` (`lib/auth-config.ts`) decide whether Better Auth registers the provider; without them a click shows "Google sign in is not configured on this deployment yet. Use your password." A failed callback returns to the page that started it with `?error=<code>`, mapped to a sentence in `lib/auth-errors.ts`.
5. Session-expiry: any 401 from the API → toast + redirect to login with return path. Empty/expired-token flows have dedicated screens with resend actions.

## 4. Key screens & states

Every screen ships with: loading skeleton, empty state, error state, and (dashboard) session-expiry handling. Mobile-first; core flows verified on a 360px viewport.

| Screen | Core elements | Acceptance highlights |
| --- | --- | --- |
| Overview | stat cards (today/yesterday, 7-day sparkline, deep-link success), top links table | Numbers match API fixtures; chart has table alternative (NFR-05) |
| Links list | search, campaign filter, status pill, copy button, per-row 30d clicks | Copy announces success to screen readers; pagination cursor-based |
| Create link | destination field, alias (availability hint), campaign select, deep-link toggle (default on, helper text "opens in the app when possible"), advanced OG fields collapsed | Invalid URL/SSRF-policy rejections show the API error verbatim; alias 409 suggests alternatives |
| Link detail | analytics tabs (Overview / Sources / Devices / Geography / Deep-link funnel), CSV export, settings (edit destination, toggle, deactivate, delete with type-to-confirm) | Definitions tooltip on every metric (ANALYTICS_SPEC §1) |
| Bio editor | 3-pane: blocks | preview | theme. dnd-kit reorder, add-block palette, visibility toggles, dirty-save bar, publish/draft badge | Username claim race → friendly 409; contrast-breaking theme override blocked client + server |
| Bio analytics | views series, per-block CTR table | matches `/bio/analytics` |
| Settings | profile, change password, sessions list, plan, delete account (support-request flow per FR-13) | |

## 5. Design system implementation

- Tokens from DESIGN_PLAN.md mapped to CSS custom properties + Tailwind theme. **Bio themes reuse the same mechanism** (`--lp-*` variables) so dashboard and public pages share one theme engine.
- The browser-side bio theme validator is `src/lib/theme-schema.ts`. It builds its zod schema from `src/lib/theme.schema.json`, which is exported from the API's Pydantic model (`uv run poe theme-schema`), so preset ids and token rules have one definition. The editor shows a contrast warning from the same resolved tokens the API enforces.
- Components: Button, Input, Select, Dialog, Sheet, Tabs, Table, Card, Badge, Tooltip, Toast, Skeleton, EmptyState, StatCard, Chart primitives, BlockRenderer (per bio block type), ThemePicker, ColorField (with contrast validator).
- Dark mode: dashboard supports system/light/dark. Public bio pages ignore it — the creator's theme is the source of truth.
- Motion: 150–200 ms ease-out transitions only; `prefers-reduced-motion` respected everywhere.
- Auth pages (`/login`, `/signup`, `/forgot-password`) use the shared warm-paper and charcoal palette, coral primary action and Garnett-first font stack via scoped `.lp-auth` styling; the dashboard keeps its own layout and dark-mode mapping.
- Dashboard first slice: `web/src/app/dashboard/page.tsx` server-loads `/me`, `/links`, per-link analytics and optional `/bio/profile`; `DashboardShell` composes shadcn primitives for overview cards, links, bio status, empty/error states and smart-link creation. Detailed scope and deferred API work live in `DASHBOARD_IMPLEMENTATION.md`.
- Marketing landing-page motion is a scoped exception: `.lp` styles, Lenis wheel scrolling and a lazy-loaded Matter.js tag illustration, all isolated from dashboard/bio tokens and disabled or reduced for `prefers-reduced-motion` (D-30).

## 6. Data-fetching patterns

- Server components for initial page loads (SEO-independent dashboard too — fewer loading waterfalls).
- Mutations via TanStack Query `useMutation` with cache invalidation on `['links']`, `['bio']`, `['analytics', id]` keys.
- Optimistic update only for block reorder (rollback on error); everything else is explicit-save.
- API client: one typed `apiFetch` wrapper (zod-validated responses in dev), central 401/429 handling.

## 7. Accessibility (NFR-05 gate)

- Keyboard: full flows operable; focus visible; modals trap and restore focus; drag reorder has keyboard alternative (move up/down buttons).
- Screen readers: labeled forms, live regions for copy/save confirmations, chart data tables.
- Contrast AA; hit targets ≥ 44px on mobile.
- Gate: axe-core automated pass + manual keyboard + one screen-reader walkthrough per milestone M4.

## 8. Public bio page rendering contract

1. SSR fetch profile + blocks from `GET /api/v1/public/bio/{username}` at `web/src/app/u/[username]/page.tsx`; cache `revalidate=60`; unknown/unpublished → branded 404.
2. Render `BlockRenderer` per block with theme CSS variables; no client JS needed except video facades and the analytics beacon (one delegated click listener + a `page-view` fetch on mount).
3. OG/Twitter meta from profile; `og:image` is post-launch.
4. The canonical path is `/@{username}`; middleware rewrites it to `/u/{username}` and lowercases names with a 301.
5. Performance: LCP < 2.5 s mid-tier Android/4G; ≤300 KB excluding avatar; fonts via `next/font` with fallbacks (currently system stacks; webfont loading deferred to the editor/polish pass).

## 9. Frontend testing

- Vitest + Testing Library: forms, validators, BlockRenderer, theme contrast util.
- Playwright (post-M3): critical journeys — signup→verify→first link→copy→analytics; bio editor save→public page shows change.
- Contract safety: API responses zod-validated in dev mode to catch backend drift early.

## 10. Build order (maps to IMPLEMENTATION_PLAN_V2.md)

P4 starts only after M3 API contracts pass: (1) app skeleton + auth screens, (2) links CRUD + overview, (3) analytics screens, (4) bio editor + public page, (5) settings + polish, (6) Playwright journeys + accessibility gate.

## 11. Marketing landing page

The public `/` page is a thin composition in `web/src/app/page.tsx`; each
section and preview is a component under `web/src/components/landing/`, and
page styles are split by role under `web/src/app/styles/landing/` (imported by
`index.css`). Its dashboard/route panels are illustrative and do
not display invented analytics. The page-name field routes to sign-up but does
not reserve a name; authenticated claiming belongs to the bio editor flow.
Visual tokens, motion scope and the current verification boundary are in
[LANDING_PAGE.md](LANDING_PAGE.md).
