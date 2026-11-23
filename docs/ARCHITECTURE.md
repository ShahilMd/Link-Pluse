# LinkPulse architecture

**Version:** 1.0 · **Reviewed:** November 1, 2026 · **Owner:** Shahil  
**Status:** Source baseline plus proposed public-launch design. No deployment, runtime capacity, or production-readiness claim has been verified by this document.

> **v2 scope note (November 22, 2026):** This document's monolith/topology, transaction, and scale rules remain authoritative. The three-pillar v2 scope adds: a deep-link routing pipeline on the redirect path ([DEEP_LINKING_ENGINE.md](DEEP_LINKING_ENGINE.md)), a publicly rendered bio surface in Next.js ([BIO_PAGES.md](BIO_PAGES.md), [FRONTEND_PLAN.md](FRONTEND_PLAN.md)), an expanded event model ([ANALYTICS_SPEC.md](ANALYTICS_SPEC.md), [DATABASE_SCHEMA.md](DATABASE_SCHEMA.md)), and v2 API contracts ([API_SPEC.md](API_SPEC.md)). The redirect hot path stays in FastAPI and remains the most performance-critical surface; the interstitial page budget is <50 KB.

Related: [PRD](PRD.md), [roadmap](ROADMAP.md), [testing](TESTING.md), [security/privacy](SECURITY.md), [decisions](DECISIONS.md), [project rules](project_rule_doc_linkpluse.md).

## 1. Architectural purpose

Build an India-first creator link-management product with dependable redirects and understandable campaign click reports. Develop the FastAPI/PostgreSQL/Alembic backend first, then a Next.js/TypeScript dashboard. Public signup and feedback-driven iteration are the launch objective; the initial research group is not an access ceiling.

Scale readiness means measurable capacity, bounded workloads, consistent state across replicas, and a tested way to increase resources. It does not mean implementing microservices, queues, caching, or distributed databases before evidence justifies them.

## 2. Inspected implementation

The November 1 baseline comprises [application code](../app/), [supplied tests](../tests/), and [Alembic revision `20261025_01`](../alembic/versions/20261025_01_initial_schema.py). Environment files and live data are not evidence for the claims here.

| Component | Existing responsibility | Important limit |
| --- | --- | --- |
| `app/config.py` | Loads required `DATABASE_URL` through settings | Settings are instantiated at import time |
| `app/database.py` | Constructs synchronous engine/session factory, declarative base, session dependency | Application engine constructed at import; session close alone is not tested transaction isolation |
| `app/models.py` | ShortLink and ClickEvents relationships/columns | No ownership, campaign, active state, session, or retention mechanism |
| `app/schemas.py` | HTTP(S)-URL create input; create and count responses | No auth, campaign, management, or filtered-report contracts |
| `app/routes.py` | Generates codes; creates links; redirects; counts events | No access control, collision recovery, or handled analytics commit failure |
| `app/main.py` | FastAPI app/router assembly and health routes | `/health/db` bypasses `get_db` and uses the imported application engine |
| Alembic initial revision | Defines link/event tables, indexes and cascade FK | Presence does not prove the migration was applied or recovery tested |

### Current request flows

1. **Create:** validate destination → generate seven-character code → insert ShortLink → commit → refresh → build short URL from request base URL → return 201.
2. **Redirect:** look up code → return 404 if absent → insert raw referrer/user-agent event → commit → return 302 with destination. Event persistence currently lies on the redirect success path.
3. **Analytics:** retrieve link by numeric ID → count all matching event rows → return retained count and link fields. This route currently has no owner check.
4. **Health:** `/health` reports process liveness. `/health/db` executes `SELECT 1` through the application engine; controlled outage behavior is not established.

Current database pooling config allows five pooled connections plus ten overflow connections **per engine/process**. Replicating the app without a total connection budget can multiply this demand. The supplied source configures Psycopg and an encrypted connection setting, but applied provider/network behavior has not been tested here.

## 3. Proposed launch topology

```mermaid
flowchart LR
    V[Public visitor] --> E[HTTPS ingress and trusted routing]
    C[Creator browser / Next.js dashboard] --> E
    E --> A[Stateless FastAPI application instances]
    A --> P[(PostgreSQL)]
    A --> M[Transactional email provider]
    A --> O[Redacted logs, metrics and alerts]
    P --> B[Backups and isolated restore process]
```

Everything beyond the inspected backend is proposed. Domain, ingress, dashboard host, email provider, observability service and backup arrangements remain decisions. Choose them against availability, security, quotas, regional latency, recoverability and operating budget. Do not assume free hosting can serve permanent public links reliably.

Begin with one modular application codebase and PostgreSQL as the durable source of truth. Prove operation across two application instances before launch even if the initial production deployment uses one. Essential sessions, quotas and suspension decisions cannot exist only in local memory or files.

## 4. Proposed application boundaries

Suggested responsibilities, not a committed directory migration:

| Boundary | Responsibilities | PRD trace |
| --- | --- | --- |
| HTTP/API | Parse/validate inputs, invoke use cases, map documented responses | FR-01–17 |
| Identity | Signup, verification, login/logout, recovery, session validity | FR-01–02 |
| Link management | Owner-safe CRUD, generated codes/aliases, status, tombstones | FR-03–06 |
| Redirect handling | Fast bounded lookup and active-state check; event attempt; redirect response | FR-06, FR-08 |
| Campaign/reporting | Owner-safe grouping, date filters, daily/source counts, bounded CSV export | FR-07, FR-09–10 |
| Abuse/limits | Shared enforcement, suspension, emergency admission controls | FR-12, FR-17 |
| Privacy/operations | Retention, deletion handling, health, metrics, recovery evidence | FR-13–14 |
| Public experience | Next.js landing, onboarding, dashboard, help and feedback | FR-11, FR-15–16 |

Keep route handlers readable and transaction ownership explicit. Extract service/query boundaries as a feature needs them; do not create layers that merely forward calls. Public redirect and expensive report logic should be separately observable and bounded within the monolith so reporting cannot consume the whole database pool.

## 5. Data ownership and persistence

| Concept | Baseline | Proposed extension / invariant |
| --- | --- | --- |
| User | Absent | One individual owner; status and identity; no team/workspace model |
| Verification/session/recovery | Absent | Expiring, revocable or single-use representations; final auth design precedes schema |
| ShortLink | ID, destination, unique code, timestamp | Owner, title, optional campaign, active/deleted status, updated timestamp |
| Campaign | Absent | Owner and name; each link belongs to zero or one campaign; prevent cross-owner assignment |
| ClickEvent | Link FK, UTC timestamp, nullable raw referrer/user-agent | Minimize to necessary sanitized metadata; no raw IP/fingerprinting; retention enforcement |
| Code tombstone | Absent | Prevent reassignment after deletion without retaining personal destination/owner data |

Use owner scoping on every management/report query, including joins, export and mutation paths. Existence of a valid link ID is not authorization. Database uniqueness is the final code/alias race guard; application pre-checks alone are insufficient. Review whether cross-owner relationships need additional database constraints as well as application checks.

Existing anonymous links need a documented migration/archive/claim policy. Never assign them to a new account by default. Determine actual data state safely before changing nullability or ownership. All schema changes use Alembic with reviewed existing-data transitions. Current `alembic/env.py` imports application database configuration; a guarded test-target path must be designed before migration tests run. The malformed Compose opening and its port/database mismatch with the guarded test target must be reconciled before startup instructions are treated as usable.

Generated codes remain case-sensitive. Proposed aliases normalize to lowercase and use the PRD's 3–12-character alphabet/reserved-route policy. Keep a single global collision domain and test generated codes versus aliases. Do not let a root redirect alias hide system routes.

## 6. Transactions and failure contracts

### Creation and aliases

Create atomically with owner and campaign checks. Handle uniqueness failures with bounded generated-code retry or documented alias conflict; rollback failed transactions before further session use. Define exhaustion response before implementation. Concurrent requests must not create duplicate codes or partial ownership data.

### Redirect and event loss

Planned contract: resolve an active link → attempt one eligible GET event → return 302. If event writing fails after successful resolution, rollback and still redirect using the already resolved destination; increment an operational loss signal. Do not rely on reading an ORM instance from a failed/expired session. Lookup failure produces controlled 503 because no destination was safely resolved. Unknown/disabled/deleted codes produce generic 404 and no event; HEAD is not counted.

The baseline does not satisfy that contract. No durable ingestion queue is planned for MVP, so analytics-write failures can lose events. Do not describe analytics as lossless or exactly-once delivery. Persisted events are counted once by aggregation; repeated HTTP requests are separate events.

### Deletion and retention

Account/link deletion, event cascades and code tombstones need an explicit transaction design. Proposed PRD retention is 90-day events, 14-day redacted logs and 30-day backups; deletion requests remove live personal/link/event data within seven days. Recovery must reapply deletion records before serving restored data. Retention jobs must be safe to rerun, bounded and observable; scheduler/deployment choice remains open.

## 7. Analytics and report contracts

- Store authoritative event times in UTC. Convert Asia/Kolkata calendar filters into half-open UTC intervals so consecutive days do not overlap.
- Show recorded requests, not unique visitors, sales, commissions or ROI. Bots, preview/prefetch requests and repeat visits may count.
- Sanitize referrer to hostname; missing/invalid referrer maps to unknown. Do not persist paths, query strings, credentials or raw user-agent merely because the baseline does.
- Daily series is zero-filled. The total, daily sum, source buckets and exported results must agree under identical filters.
- MVP campaign reports use **current membership**. Moving a link regroups retained history; destination edits preserve history. Surface both caveats.
- Bound date ranges, pages and exports. Review link/date index and owner/campaign query plans on representative synthetic data before declaring capacity. Exact index choices follow evidence.
- Retained-event counts cannot be labeled lifetime counts beyond the retention window. Persistent aggregates require a separate decision and reconciliation tests.

## 8. Security and public onboarding boundaries

Public signup requires verified email before link creation, safe token expiry/reuse handling, recovery and rate limits. Choose auth/session design before adding tables; do not custom-build cryptography. Cookie-based flows need reviewed cookie and CSRF controls; CORS/proxy trust and public-origin configuration must match the chosen deployment. The current request-derived short URL is not the planned trusted-origin guarantee.

Submitted URLs are untrusted. Enforce the PRD destination policy without server-side fetching. Do not add previews, crawlers or webhooks implicitly. A syntactically acceptable URL can still be abusive; provide suspension, reporting and operator response. See [SECURITY.md](SECURITY.md) for controls and review gates.

## 9. Scale and cost envelope

Use PRD §9.1 as the source of truth for provisional targets:

| Dimension | Proposed launch test |
| --- | --- |
| Data | 1,000 creators, 100,000 links, 1 million retained events |
| Redirect throughput | 20 requests/second sustained expected peak; prove 40 requests/second for 30 minutes as 2× headroom |
| Burst | 100 requests/second for five minutes |
| Concurrent management | 20 dashboard sessions, including five filtered reports |
| Latency/error | Redirect p95 ≤300 ms, p99 ≤1 second, valid-request errors ≤0.1%; report p95 ≤2 seconds |

These are proposed, not measured. Dataset and throughput dimensions are independent: 20 requests/second continuously generates about 51.8 million events per 30 days. Model average traffic, event size/index overhead, retention, backups and email costs separately. Do not extrapolate the 1-million-row fixture into a 90-day capacity promise.

Connection planning records: instances × workers × maximum connections per engine, plus migration/maintenance/monitoring headroom, must fit the database/provider limit. Demonstrate total behavior under multi-instance concurrency and bounded reports.

Prefer measured query/index and capacity improvements first. Add stateless replicas within DB limits. Introduce caching, asynchronous ingestion, aggregates or partitioning only when traces/load tests identify a bottleneck; document correctness, invalidation, delivery/loss, privacy and restore implications first. Revalidate edits/suspensions when any redirect cache is introduced.

## 10. Operations and deployment gates

- Separate local development, guarded PostgreSQL tests, staging and production credentials/data. Destructive test work never targets shared or production databases.
- CI runs relevant isolated tests and migration checks. Deploy reviewed artifacts with a rollback/recovery procedure; migration compatibility is part of release review.
- Liveness must not depend on the database. Readiness checks dependency health with controlled failure responses and no internal detail.
- Measure request latency/errors, event-write loss, DB pool pressure, quota/storage and backup age; use redacted logs without destination query strings or tokens.
- Proposed service objective: ≥99.9% valid-link redirect availability over rolling 30 days. Seven days of stable staging observation supports launch readiness but cannot prove the future production SLO.
- Daily backups target RPO ≤24 hours and rehearsed RTO ≤4 hours. Restore into isolation and record timing/data checks; reapply deletion records before resuming service.
- Alerts at 70%/90% of relevant quotas and safe capacity; pause promotion and investigate on PRD error/latency triggers. Test signup/expensive-work admission controls while preserving valid redirects where possible.

## 11. Implementation and review sequence

1. Establish safe import/database wiring and commit-safe test isolation; prove it before API writes.
2. Test current link/redirect/count contracts, then implement collision/failure/validation improvements one reviewed step at a time.
3. Decide auth/ownership and anonymous-data migration; implement verified public signup and two-user isolation.
4. Add link management/campaign/reporting with deterministic metrics and bounded queries.
5. Add Next.js public onboarding/dashboard/help/feedback against tested API contracts.
6. Rehearse production-equivalent two-instance, load, outage, retention/deletion and restore behavior; select and fund hosting only through a recorded budget decision.

Each step ends with developer explanation, acceptance evidence, review and updated docs. See [DECISIONS.md](DECISIONS.md) for unresolved auth, hosting/email, limits, domain, migration and scheduling choices. No source reorganization or feature implementation is performed by this document.

## Visual guides

See [application and feature flows](APPLICATION_FLOWS.md) for current/planned diagrams and [backend development order](BACKEND_DEVELOPMENT_ORDER.md) for 24 dependency-ordered implementation slices and six evidence gates. The diagrams supplement this plan; they do not establish completed functionality.
