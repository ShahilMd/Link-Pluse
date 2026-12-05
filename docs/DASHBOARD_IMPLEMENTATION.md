# LinkPulse Dashboard Implementation

**Status:** First dashboard vertical slice  
**Date:** November 30, 2026  
**Scope:** Authenticated creator dashboard at `/dashboard`

> **Environment note:** Better Auth now uses the configured Supabase Postgres
> connection through `AUTH_DATABASE_URL` in `web/.env.local`. The local
> `127.0.0.1:5433/linkpulse_auth` database remains test-only and is not used by
> the running web app.

## Product boundary

The dashboard is a consumer of the resource API. It must not invent analytics
or expose controls for endpoints that do not exist yet. The first slice uses
the currently implemented backend contracts:

The dashboard uses the shared warm-paper canvas, charcoal text and coral
actions, with a matching charcoal dark mode. Semantic success and status
feedback remains green. The dashboard skin is scoped to `.lp-dashboard`, while
its tokens follow the same site-wide roles as landing and auth.

| API | Dashboard use |
| --- | --- |
| `GET /api/v1/me` | Creator name, email, plan and verification state |
| `GET /api/v1/links` | Link inventory, destination, short URL and pagination cursor |
| `POST /api/v1/links` | Create a smart link |
| `GET /api/v1/links/{id}/analytics` | Per-link recorded click totals |
| `GET /api/v1/bio/profile` | Bio page status, username and block count |
| `PUT /api/v1/bio/profile` | Reserved for the editor slice; not faked in the overview |

The API currently does **not** implement link patch, activation/deactivation,
delete, analytics overview, campaigns, CSV reports or bio analytics. The UI
labels those areas as upcoming rather than rendering fabricated controls or
metrics.

## Information architecture

1. **Overview** — account health, link totals, recorded taps and bio page status.
2. **Smart links** — create and review links; destination and deep-link state.
3. **Bio page** — entry point and current profile readiness.
4. **Analytics** — link-level click totals now; breakdown and date-range reports
   follow the analytics expansion endpoints.

Desktop uses a persistent rail plus a content canvas. Mobile collapses the rail
into a compact header. The first screen prioritizes the next useful action:
creating a link.

## Component strategy

Use shadcn/ui source components as the shared vocabulary:

- `Card` for dashboard surfaces
- `Button` for actions
- `Badge` for status and capability labels
- `Input` for link creation fields
- `Avatar` for the account menu
- `DropdownMenu` for account actions
- `Separator` for rail grouping
- `AnimatedThemeToggler` from `@magicui`, backed by the existing dashboard
  semantic tokens

Feature composition lives in
`web/src/components/dashboard/dashboard-shell.tsx`; generic primitives stay
in `web/src/components/ui/`. Do not create a second card, badge, or button
system.

## Data model used by the screen

The overview derives only from API responses:

- **Links:** `id`, `short_code`, `short_url`, `original_url`,
  `deep_link_enabled`, OG fields and `created_at`
- **Analytics:** `short_code`, `original_url`, `total_clicks`, `created_at`
- **Account:** `display_name`, `email`, `plan`, `email_verified`
- **Bio:** `username`, `status`, `blocks`, `theme`

Derived values are transparent counts: total links, sum of returned per-link
recorded clicks, links with deep-link routing enabled and block count. A link
with no analytics response is shown as unavailable, never as zero.

## Acceptance criteria

- Unauthenticated visitors still redirect to `/login`.
- The dashboard renders with empty, populated and partial-API states.
- No raw user agent, IP, invented percentage or invented tap count is shown.
- Creating a link sends the backend-supported fields and refreshes the server
  data.
- Link cards expose the public short URL and original destination.
- Deep-link enabled/disabled state is visible without relying on color alone.
- Theme toggle changes the dashboard theme and respects reduced motion.
- Keyboard users can reach navigation, actions, the account menu and the theme
  toggle with visible focus.
- Layout has no horizontal overflow at 320px.
- `pnpm typecheck` and `pnpm build` pass.

## Deferred work

1. Bio editor: username claim, profile PUT, block CRUD and reorder.
2. Link edit/deactivate/delete once the resource API exposes those routes.
3. Analytics overview with daily series, source apps, referrers, devices,
   countries and deep-link funnel after `AN-02`.
4. Campaign management and CSV export after the campaign/report APIs land.
5. Shared toast provider and authenticated sign-out feedback.
