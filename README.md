# LinkPulse

**Links that open the app. One page for everything.** — a URL-management platform for creators:

- **Smart Links** with deep-link routing: taps open the destination in its native app instead of a logged-out in-app WebView.
- **Bio Pages**: one themed public page (`/@username`) for everything a creator shares.
- **Analytics**: honest recorded-tap analytics — sources, devices, source apps, deep-link outcomes, CSV reports.

## Stack

FastAPI · SQLAlchemy · Alembic · PostgreSQL (backend, redirect service) · Next.js 15 + TypeScript + Tailwind (dashboard & bio pages)

## Quickstart

```bash
uv sync                      # install backend deps
docker compose up -d db      # local PostgreSQL
cp .env.example .env         # set DATABASE_URL (see app/config.py)
uv run poe db-upgrade        # apply migrations
uv run poe dev               # serve API on :5001
uv run pytest                # run tests (isolated DB guard)
```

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
