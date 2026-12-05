# LinkPulse marketing landing page

**Status:** Redesigned in the web app · **Updated:** December 3, 2026

The marketing page takes visual direction from the Slite reference inspected
with REA (`https://slite.com/`; capture `ev_c2f54b2e4561ddf29b17578ef1291e068cb7a2679711d36dd94e79c2ebd05486`):
warm paper surfaces, charcoal typography, coral actions, a centered display
hero, product UI previews and a varied long-page rhythm. LinkPulse uses its
own copy, logo, supported destinations and interface examples; it does not
reuse Slite's source, assets or copy.

## Implementation boundary

- Route: `web/src/app/page.tsx` (a thin composition of the section components).
- Landing-only components: `web/src/components/landing/`, with page sections in
  `sections/`, shared previews in `previews/` and copy in `content/`.
- Landing-only styles: `web/src/app/styles/landing/`, imported in cascade order
  by `index.css` (tokens, primitives, one file per section, then responsive and
  reduced-motion rules), scoped beneath `.lp`. Shared brand tokens live in
  `web/src/app/globals.css`; auth and dashboard map to the same warm-paper,
  charcoal and coral palette.
- Desktop navigation uses the shared `web/src/components/ui/navigation-menu.tsx`
  (Base UI) with viewport-centered Solutions and Features mega menus, a sliding hover pill, and
  direct Integrations, Resources and Pricing links. Menu copy is limited to
  shipped LinkPulse behavior; listed destinations come from the enabled
  deep-link adapters. The popup is portalled to `<body>`, so `nav.css` styles
  the popup surface with global brand tokens. The mobile disclosure keeps the
  same menu destinations in a scrollable panel. The shared `cn` helper lives in
  `web/src/lib/utils.ts`.
- Font: Garnett is the preferred family, with local General Sans as the
  fallback. No Garnett webfont is bundled; add one only when a licensed file
  is supplied.
- The dashboard and route panels are illustrative interface previews, not live
  analytics. They avoid invented tap totals and conversion percentages.

## Visual system

| Role | Value |
| --- | --- |
| Text | `#2c2f34` |
| Muted text | `#6e7076` |
| Page ground | `#fcf8f2` |
| Raised surface | `#fffdf9` |
| Sunken surface | `#f3e5d8` |
| Border | `#e8d9cb` |
| Accent | `#f67748` |
| Display / body | Garnett, falling back to General Sans |

The page uses a centered hero, product UI frame, three product pillars, an
app-routing illustration, a creator-page preview, an honest analytics example,
privacy details, pricing status and FAQ. No customer counts, testimonials,
live analytics or unpublished prices are invented.

## Motion and accessibility

- Navigation uses the Base UI menu on desktop (hover pill, Enter/Space to open,
  Escape to close with focus returned to the trigger, Tab into the open panel)
  and a native disclosure for the full-height phone menu.
- Feature previews are labelled illustrative, not live account analytics.
- The FAQ uses the BoardUI accordion built on React Aria disclosures. Its
  controls expose expanded state, keep collapsed answers findable, and retain
  visible keyboard focus.
- Navigation and subtle hover states move; reduced motion removes those
  transitions.
- The creator-facing bio editor is still in progress; the landing page says so
  rather than implying a user can configure a public page today.

## Verification boundary

The Slite reference was captured with REA at 1440×1000, including DOM,
accessibility and a top-viewport screenshot. Local `pnpm typecheck` and
desktop/mobile browser checks are the implementation gates. Authenticated
dashboard screenshot verification still requires a test session, and a full
manual screen-reader audit remains outstanding.

Motion dependencies and their scope are recorded in
[D-30](DECISIONS.md#d-30--landing-page-motion-stays-scoped-to-the-marketing-surface).
