# AGENTS.md — LinkPulse

Read this file fully before touching code. Then read the doc for the pillar you are working on.

## 1. What LinkPulse is

A production URL-management SaaS for creators with three pillars:

1. **Smart Links** — short URLs with a **deep-link routing engine**: taps open the destination in its native app (YouTube, Instagram, Spotify…) instead of a logged-out in-app WebView.
2. **Bio Pages** — one themed public page per creator (`/@username`) holding all their links/blocks.
3. **Analytics** — honest recorded-tap analytics: sources, devices, source apps, deep-link outcomes, CSV reports.

Owner/developer: **Shahil**. Approach: learning-first, small verified steps, no feature is "done" without test evidence.

## 2. Tech stack (do not change without a recorded decision in docs/DECISIONS.md)

| Layer | Stack |
| --- | --- |
| Backend | Python 3.12+, FastAPI, SQLAlchemy 2.x (sync sessions), Alembic, PostgreSQL 15+, Psycopg 3 |
| Frontend | Next.js 15 (App Router), TypeScript strict, Tailwind v4 + shadcn/ui, TanStack Query, react-hook-form + zod, Recharts, dnd-kit |
| Public bio page | Next.js SSR (`u/[username]`) |
| Identity | Better Auth 1.7 in the web app; the API verifies its RS256 JWTs through the JWKS endpoint (`app/auth/`) |
| Redirect + interstitial | **FastAPI only** — never Next.js; interstitial must stay <50 KB |
| Package/task runner | `uv` + `poe` tasks (`uv run poe dev`, `db-upgrade`, `db-downgrade`) |
| Tests | pytest (backend, isolated DB — see §5), Vitest + Testing Library + Playwright (frontend) |
| Web app | Next.js 15 App Router, TypeScript, Tailwind v4, in `web/`; Better Auth with the `jwt()` plugin |

## 3. Documentation map

| File | Read when |
| --- | --- |
| `docs/project_rule_doc_linkpluse.md` | Always — workflow & engineering rules |
| `docs/PRD.md` | Requirements, launch gates, NFRs (v1.1 + v2 scope note) |
| `docs/PRODUCT_VISION.md` | Why the three pillars exist; v2 decisions D-2.1–D-2.6 |
| `docs/ARCHITECTURE.md` | System boundaries, transactions, scale rules |
| `docs/DEEP_LINKING_ENGINE.md` | Anything on the redirect path, UA detection, adapters, interstitial |
| `docs/BIO_PAGES.md` | Bio page model, blocks, themes, editor |
| `docs/ANALYTICS_SPEC.md` | Event shapes, metrics, honesty labels, retention |
| `docs/DATABASE_SCHEMA.md` | Tables, invariants, migration sequence |
| `docs/API_SPEC.md` | Endpoint contracts, limits, error format |
| `docs/FRONTEND_PLAN.md` | Next.js structure, screens, testing |
| `docs/DESIGN_PLAN.md` | Tokens, themes, brand |
| `docs/LANDING_PAGE.md` | Marketing landing page, scoped tokens and motion boundary |
| `docs/IMPLEMENTATION_PLAN_V2.md` | **Task cards with acceptance criteria — work from here** |
| `docs/ROADMAP.md`, `docs/TESTING.md`, `docs/SECURITY.md`, `docs/DECISIONS.md` | Gates, testing strategy, security controls, open decisions |

## 4. Workflow (mandatory, from project rules)

**Understand → Design → Acceptance criteria → Implement → Test → Review → Document → Proceed**

- One task at a time from `IMPLEMENTATION_PLAN_V2.md`; respect `Depends-on`.
- Make the **smallest change** that satisfies the acceptance criteria. No drive-by refactors.
- Every schema change = one reviewed Alembic revision, tested upgrade AND downgrade on an isolated DB.
- Update docs when behavior changes. A doc that disagrees with code is a defect.
- Never claim "production-ready"; show evidence.

## 5. Safety rules (hard constraints)

- **Never** run destructive tests/migrations against anything but the guarded test DB (`127.0.0.1:5433/linkpulse_test` per `tests/conftest.py`). Production/shared DBs are off-limits.
- **Never** commit secrets; `.env` stays out of git.
- **No git mutations** (commit/push/rebase/reset) unless Shahil explicitly asks.
- No server-side fetching of user-submitted URLs, ever (FR-12).
- Raw user-agent strings and IP addresses are **never persisted** — parsed fields only (NFR-01).
- Never handle a password, a session token or a verification token in the API. It verifies signed tokens and nothing else.
- Better Auth and the resource API may share the configured Supabase Postgres
  project when required by deployment, but their tables and migrations remain
  logically separated (`auth_*` versus resource tables). Never run an auth
  migration against the guarded test database, and never use an auth migration
  to alter resource tables.
- The redirect hot path must stay fast and dependency-light: no new blocking I/O without a recorded decision.

## 6. Coding standards

- Backend: typed function signatures, Pydantic v2 schemas at the HTTP boundary, owner-scoping on every query, bounded retries on uniqueness collisions, transactions rolled back before session reuse after errors.
- Errors use the API_SPEC error envelope; public redirect failures are generic and non-disclosing.
- Frontend: server components by default, client components where interactivity demands; zod-validate API responses in dev; accessible components (keyboard + screen reader) as a gate, not a nice-to-have.
- Naming/formatting: follow the existing files; `ruff`-compatible Python, ESLint defaults in the web app.

## 7. Definition of done (per task)

1. Every acceptance bullet in the task card is demonstrably true (test output, migration log, device-matrix row, or screenshot).
2. Failure paths tested, not just happy paths.
3. Privacy/security invariants in §5 hold.
4. Docs updated; open questions recorded in `docs/DECISIONS.md`.

## 8. Current state (as of Nov 27, 2026)

- Implemented: the link engine (trusted origin, destination and alias policies, collision retry, failure contract), the deep link engine (client classification, platform adapters, Android intent, iOS interstitial, crawler metadata, funnel events), accounts and ownership (Better Auth, JWT verification, owner scoped resources), the web application shell with sign up, verification, sign in, recovery, Google sign-in and a first dashboard, the bio-page pillar API (profile claim and read, full block CRUD with reorder, the ten-preset theme engine with plan gating and AA contrast checks, migration `20261123_05`), the public bio page (`GET /api/v1/public/bio/{username}`, `page-view` and `block-click` beacons, the SSR renderer at `web/src/app/u/[username]/page.tsx`, `BlockRenderer` for all block types, CSS-variable theming, OG/Twitter meta, branded 404, `/@username` middleware rewrite), the reference-inspired marketing landing page with isolated styles and motion (`web/src/app/page.tsx`; username entry begins sign-up but does not reserve a name), and warm branded auth surfaces (`web/src/app/auth.css`) shared by sign-in, sign-up and password recovery.
- Test evidence: 315 Python tests against the guarded database, clean `pnpm typecheck` and `pnpm build`, plus an end-to-end dev-server check of a 7-block `sunset-pop` page that worked without JS, recorded `page_view` and `block_click` rows, and passed a CORS preflight. Landing and auth pages were visually checked in Chromium at desktop/mobile sizes; the username field, auth route links, keyboard focus ring and FAQ keyboard interaction were exercised.
- Not started: the bio editor UI, campaigns, the analytics v2 endpoints, the dashboard design system, QR codes, custom domains.
- Known gaps: the rate limiter is per process and must move to a shared store before more than one replica; the email transport writes to a local outbox until a provider is chosen; the links that existed before accounts did stay ownerless and are not listed for anyone; the device test matrix for the deep link adapters still needs real phones; public page webfonts are not loaded yet (system stacks only).

### Running it locally

```bash
docker compose up -d db-test          # guarded Postgres, also creates linkpulse_auth
uv run poe db-upgrade                 # API schema
uv run pytest                         # API tests
cd web && pnpm install
cp .env.example .env.local            # then set BETTER_AUTH_SECRET
pnpm auth:migrate                    # auth server schema
pnpm dev                             # web app on :3000
uv run poe dev                       # API on :5001
```
