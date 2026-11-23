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
| Redirect + interstitial | **FastAPI only** — never Next.js; interstitial must stay <50 KB |
| Package/task runner | `uv` + `poe` tasks (`uv run poe dev`, `db-upgrade`, `db-downgrade`) |
| Tests | pytest (backend, isolated DB — see §5), Vitest + Testing Library + Playwright (frontend) |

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

## 8. Current state (as of Nov 22, 2026)

- Implemented: link creation, 302 redirect with synchronous event insert, total-click count, health endpoints, initial migration (see PRD §5 inventory).
- In progress: P0 test isolation (ROADMAP §6 backlog T-001…T-009).
- Not started: auth/ownership, deep-link engine, bio pages, analytics v2, dashboard.
- Known baseline gaps: no auth/ownership, raw referrer+UA stored (must be replaced, DATABASE_SCHEMA rev 04), redirect blocked by analytics commit, `/health/db` bypasses session override.
