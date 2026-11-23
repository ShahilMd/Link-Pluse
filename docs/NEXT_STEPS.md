# LinkPulse next development steps

A learning guide for Shahil | November 3, 2026

Start with the analytics endpoint. Finish proving the existing create, redirect and count workflow before adding new product features. Then strengthen database safety, migrations and link reliability, followed by public accounts, creator features and launch operations.

### Where we are now

You have reported passing the database connectivity/table checks, create-link success/invalid/missing-field tests, redirect response test, one-click event test and unknown-code/no-event test. The current source contains these API tests and the savepoint-based fixture. These results are useful progress, not a claim that the whole backend is ready to launch.

- Transaction learning: the endpoint can commit its savepoint while fixture teardown rolls back the outer transaction. You also reported a zero-row check after cleanup. Failure-path and broader configuration isolation still need verification.

- Current API: create a link; redirect a code; read a link’s stored click count. The analytics endpoint currently has no authentication; test its baseline locally, but owner authorization is mandatory before public release. Accounts, owner authorization, campaigns, link lifecycle management, filtered reports and the dashboard are future work.

### Your very next task

Create tests/test_analytics.py. Write one test that creates a link, requests GET /api/v1/links/{link_id}/analytics before any visit, and checks 200 plus total_clicks equal to zero. Compare its code and normalized destination with the create response. Check that created_at is present and parseable; do not compare it with an exact current clock value.

- Use the numeric link ID in the analytics path. The redirect path uses the short code. These are different identifiers.

- An analytics read should not create a click event. Verify that the link still has zero events after reading it.

Completion evidence: show the test, explain the request/query/assertions, run the focused analytics test file and share the result for review. Only then add the next case.

### Safety boundary for the next session

Continue using the guarded local test database and get_db override. Do not call /health/db, run broad database checks or execute Alembic commands until their direct application-engine/configuration paths are isolated. The application is imported before the current DSN guard; this needs a separate review even though the route tests passed.

## The next learning sessions

Use this sequence as a practical checklist. Each session ends with developer explanation, focused test evidence and review. A session may need several small changes; the numbers are an order, not a daily deadline.

### Sessions 1 to 5 finish the analytics baseline

- 1  Zero-click analytics. Create a link, read analytics before a visit, check the normalized URL/code and zero count; confirm the read does not add an event.

- 2  Counts after visits. Redirect once and read a count of one; redirect again and read two. Keep follow_redirects=False. Repeat visits are requests, not unique people.

- 3  Counts belong to the correct link. Create links A and B, visit A twice and B once, then verify counts of two and one. This tests the short_link_id filter.

- 4  Missing link analytics. Choose a confirmed nonexistent numeric ID. Expect 404 and unchanged event count; avoid relying on a particular global ID sequence.

- 5  Invalid ID and regression review. Pass a non-integer ID and expect validation rejection. Rerun only the known safe create/redirect/analytics/isolation tests, then review current behavior and remaining gaps.

### Sessions 6 to 11 establish safe change and failure handling

- 6  Configuration isolation. Inventory app imports, /health/db, Alembic and any startup hooks. Reconcile the Compose configuration with the actual local test container. Guard every database target before connection/mutation.

- 7  Rollback failure paths. Prove repeated commits and session rollback still remain inside the outer transaction. Verify fixture cleanup after an intentionally failing assertion using an isolated controlled check, not a permanently failing suite.

- 8  Migration verification. Create a guarded disposable migration database, apply the initial revision and inspect schema/constraints. Do not reuse fixture create_all as proof of Alembic correctness.

- 9  URL and public-origin contracts. Agree HTTP(S), input bounds, credentials/private-literal/self-loop policy, reserved routes and a trusted configured origin. Implement and test reviewed errors and failed-write rollback before extending code generation.

- 10  Collision design and tests. Force generated-code collisions deterministically. Agree bounded retry, rollback and exhaustion responses before implementing them; test real uniqueness behavior in PostgreSQL.

- 11  Redirect write failure. Resolve a destination, force event persistence to fail, and implement clean rollback plus a redirect and an observable loss signal. Separately test controlled lookup outage behavior. These are planned changes, not behavior to assume today.

After session 11, review the link foundation before expanding the schema. Additional edge cases are selected for a real rule or risk; do not grow the suite simply to increase test count.

## Backend implementation after the baseline

Keep the backend-first direction and public creator launch goal. Scale, privacy, abuse prevention and hosting feasibility are design concerns throughout these phases. Load proof and operational rehearsals happen once the relevant paths exist.

### Phase 1 strengthen the link engine

Finish the sessions above, then add the destination policy, bounded input, trusted configured short-link origin, reserved routes and transaction/error mapping. Review privacy minimization before retaining more click data: sanitized referrer hostname, with unknown where unavailable; no unnecessary raw user-agent or visitor identifiers. Start a minimal CI gate only after local isolation is proven.

### Phase 2 public identity and ownership

Choose established auth/session and email approaches. Decide how existing anonymous links are handled before ownership backfill. Build public signup, verification, login/logout and recovery with limits from the first account feature. Then enforce owner checks on every management and report path, tested with two users. Do not publish private analytics until this gate passes.

### Phase 3 the useful creator workflow

Build owner-only link listing/search, destination/title edits, pause/reactivate and deletion. Complete custom aliases and no-reassignment tombstones. Add flat campaigns with one optional campaign per link and owner-safe assignment. Then add bounded date/daily/source analytics and CSV using one shared filter/count definition. UTC storage and Asia/Kolkata calendar filters must agree; CSV and dashboard totals must match.

### Phase 4 the public product surface

Hand tested API contracts to the Next.js/TypeScript dashboard. Complete mobile and keyboard-friendly signup, campaign/link management, analytics and export. Add the landing page, onboarding/help, clear usage limits, privacy/terms, feedback and support. Begin the frontend after the contract gate; backend operational work can continue alongside integration.

### Phase 5 operations and measured growth

Enforce shared sessions, quotas, suspension and rate limits across replicas. Implement retention and verified account deletion. Select hosting, domain, email and a cost ceiling; verify monitoring, backup/restore, overload handling and deployment recovery. Run the PRD capacity tests and integrated creator journey before the public launch review. After release, use feedback and operating data to prioritize small changes.

Keep billing, teams, custom domains, conversion attribution and AI outside the initial release unless the PRD changes. Add caching, workers or partitioning only when measurements justify them and correctness/recovery semantics are reviewed.

## Review gates and how we will work

### What counts as completion

- A test step: explain the expected behavior; use the guarded database; show successful assertions and relevant negative/failure cases; review the result and update the progress record.

- A feature step: state the customer need and PRD IDs; agree API/schema behavior; implement a small slice; verify ownership, transactions, privacy and resource bounds; review migrations and recovery implications.

- A release step: demonstrate the full public creator journey, independent owner isolation, honest report semantics, working support/abuse controls, measured capacity and isolated recovery. Shahil records the go/no-go decision.

### Targets that still need evidence

The PRD’s provisional capacity envelope is 1,000 creators, 100,000 links and 1 million retained events. Its load gates include 40 redirects/second for 30 minutes and a 100/second five-minute burst, with concurrent management/report work. These are engineering hypotheses, not proven capacity or audience forecasts. Model average event volume, retention and cost separately.

Public signup is the release goal. The January 1 to February 1, 2027 window remains a planning target. Near-zero development spend does not prove that reliable public hosting, email, monitoring and backups will be free. Review budget, capacity and date when measurements become available.

### Progress note after every reviewed step

Record the date, task, changed files, relevant requirement IDs, checks run and results, what you learned, remaining risk and the next small task. User-reported passes and independently executed checks should be distinguishable. This guide records reported progress and source review; it does not add new test-run evidence.

### Companion reading

- NEXT_STEPS.md is the immediate learning guide. BACKEND_DEVELOPMENT_ORDER.md contains B01–B24 and the six dependency gates. ROADMAP.md carries milestone timing and decisions.

- PRD.md defines scope and acceptance criteria. ARCHITECTURE.md explains current/proposed boundaries. TESTING.md defines test safety and evidence. SECURITY.md covers controls and incidents. DECISIONS.md holds accepted choices and open questions.

- APPLICATION_FLOWS.md and diagrams/index.html show current code, proposed user journeys, features and development dependencies. They are design aids, not proof of completed implementation.

### What we do when you return

Start only session 1: analytics for a newly created link with zero clicks. We will explain its purpose, write or review that test, run the focused check, and then proceed to visit-count tests. No account, campaign or dashboard implementation is part of this document task.

## Repository links

[PRD.md](PRD.md) · [ROADMAP.md](ROADMAP.md) · [BACKEND_DEVELOPMENT_ORDER.md](BACKEND_DEVELOPMENT_ORDER.md) · [ARCHITECTURE.md](ARCHITECTURE.md) · [TESTING.md](TESTING.md) · [SECURITY.md](SECURITY.md) · [DECISIONS.md](DECISIONS.md) · [APPLICATION_FLOWS.md](APPLICATION_FLOWS.md)
