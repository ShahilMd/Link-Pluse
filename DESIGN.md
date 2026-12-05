# Design

## Brand Commitments

The LinkPulse brand is built on a warm paper + charcoal + coral system with the following deliberate color palette:

- **Canvas**: `#fcf8f2` — off-white base for the page background; used deliberately as the surface ground, not a reflexive "tasteful" warm off-white. This is the `.lp` and `body` background.
- **Surface**: `#fffdf9` — warm off-white for cards, modals, and elevated elements; provides a slightly warmer alternative to canvas with 10.61:1 contrast against ink `#2c2f34`.
- **Ink**: `#2c2f34` — primary text color; used for body copy, headings, and default text.
- **Muted Ink**: `#6e7076` — secondary text color for captions, metadata, and non-critical text; 12.70:1 contrast on canvas, 10.61:1 on surface.
- **Coral (decorative)**: `#f67748` — accent color for decorative elements, highlights, and subtle emphasis.
- **Coral (strong/focus)**: `#af431c` — primary interactive state color; used for links, buttons, focus rings; meets 5.08:1 contrast ratio.
- **Peach/Secondary**: `#f5e1d3` — used sparingly for background accents, hover states, and complementary elements.

## Color Usage Rules

1. **Canvas `#fcf8f2`** is the deliberate page background ground. It is not the "safe warm off-white" default AI SaaS surface—it is LinkPulse's specific canvas token, chosen as part of the warm paper + charcoal + coral system (Decision D-37).

2. **Surface `#fffdf9`** is used for cards, modals, and elevated sections (`.lp-ref-band`, `.lp-ref-card`, etc.).

3. **Ink `#2c2f34`** for primary text; **Muted Ink `#6e7076`** for secondary text. Both have WCAG AA+ contrast against canvas and surface.

4. **Coral `#f67748`** fills/decorative; **Coral `#af431c`** text/focus. The strong coral meets 5.08:1 contrast against canvas and surface.

5. **Peach `#f5e1d3`** is used as a secondary accent sparingly (hover states, notification badges). It has 10.61:1 contrast against ink and 4.46:1 against muted ink (below AA for body text, so used decoratively only).

## Color Application

- `.lp { --lp-text: var(--brand-ink); --lp-surface: var(--brand-canvas); --lp-accent: var(--brand-secondary); }`
- Body: `background: var(--brand-canvas)` (i.e., `#fcf8f2`)
- Surface sections: `background: var(--brand-surface)` (i.e., `#fffdf9`)
- Interactive elements: `color: var(--brand-secondary-strong)` (i.e., `#af431c`) for focus/active states
