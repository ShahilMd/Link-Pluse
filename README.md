# LinkPulse

**Links that open the app. One page for everything.** — a URL-management platform for creators:

- **Smart Links** with deep-link routing: taps open the destination in its native app instead of a logged-out in-app WebView.
- **Bio Pages**: one themed public page (`/@username`) for everything a creator shares.
- **Analytics**: honest recorded-tap analytics — sources, devices, source apps, deep-link outcomes, CSV reports.

## Stack

FastAPI · SQLAlchemy · Alembic · PostgreSQL (backend, redirect service) · Next.js 15 + TypeScript + Tailwind (dashboard & bio pages)

## Quickstart

```bash
# API
uv sync                      # install backend deps
docker compose up -d db-test # guarded Postgres + the auth database
cp .env.example .env         # set DATABASE_URL (see app/config.py)
uv run poe db-upgrade        # apply migrations
uv run poe dev               # serve API on :5001
uv run pytest                # run tests (isolated DB guard)

# Web application (dashboard, accounts, bio pages)
cd web
pnpm install
cp .env.example .env.local   # set BETTER_AUTH_SECRET (openssl rand -base64 32)
pnpm auth:migrate            # create the auth schema
pnpm dev                     # serve the app on :3000
```

The API and the web app run side by side: the browser stays on the app
origin, the web app signs each API call with a bearer token, and the API
verifies it against the auth server's public keys.

## Documentation

Start with [AGENTS.md](AGENTS.md) (build rules), then:

| Doc | Content |
| --- | --- |
| [docs/PRODUCT_VISION.md](docs/PRODUCT_VISION.md) | v2 vision — the three pillars and why |
| [docs/PRD.md](docs/PRD.md) | Requirements, launch gates, NFRs |
| [docs/IMPLEMENTATION_PLAN_V2.md](docs/IMPLEMENTATION_PLAN_V2.md) | Phased, agent-executable task cards |
| [docs/DEEP_LINKING_ENGINE.md](docs/DEEP_LINKING_ENGINE.md) | The in-app-browser escape engine |
| [docs/BIO_PAGES.md](docs/BIO_PAGES.md) | Link-in-bio spec |
| [docs/ANALYTICS_SPEC.md](docs/ANALYTICS_SPEC.md) | Metrics, honesty rules, retention |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) · [docs/DATABASE_SCHEMA.md](docs/DATABASE_SCHEMA.md) · [docs/API_SPEC.md](docs/API_SPEC.md) | System design |
| [docs/FRONTEND_PLAN.md](docs/FRONTEND_PLAN.md) · [docs/DESIGN_PLAN.md](docs/DESIGN_PLAN.md) | Web app & brand |
| [web/src/lib/auth.ts](web/src/lib/auth.ts) | Better Auth configuration (the identity provider) |

## Current backend implementation status

See [BACKEND_STATUS.md](BACKEND_STATUS.md) for the dashboard/API coverage,
the AN-02a per-link, AN-02b account-wide, AN-02c campaign and AN-02d bio analytics
contracts, test evidence, the pending PostgreSQL verification gate and remaining slices.

For the current React/Vite frontend integration, including the required server-side
resource bridge, actual endpoints, TypeScript contracts and UI mapping, see
[FRONTEND_INTEGRATION.md](FRONTEND_INTEGRATION.md).
