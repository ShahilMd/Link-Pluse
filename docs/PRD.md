# LinkPulse — Product Requirements Document

**Version:** 1.1 · **Baseline reviewed:** November 1, 2026 · **Status:** Proposed public-launch requirements; implementation baseline inspected, runtime not verified.

**Product owner / developer:** Shahil. **Target:** public creator launch between January 1 and February 1, 2027 (2–3 calendar months from November 1, 2026). Aim for a January 24 readiness review; February 1 is the latest planning target, not a release promise. Security and reliability gates take priority over the date.

## 1. Purpose and source of truth

This document defines whom LinkPulse serves, the smallest useful public release, and evidence required to ship it. A requirement below describes intended behavior unless explicitly marked as present in source. No feature is certified production-ready by this document.

Sources reviewed:

- `app/schemas.py`, `app/routes.py`, `app/models.py`, `app/main.py`, `app/database.py`, `app/config.py`.
- `tests/test_short_code.py`, `tests/test_health.py`, `tests/test_database.py`, `tests/conftest.py`.
- `docs/project_rule_doc_linkpluse.md`; additionally, the initial Alembic migration and `pyproject.toml` for baseline context.
- The project chat “Analyze Codebase Roadmap,” including the user's audience, market, stack, budget, and launch decisions. Earlier assistant proposals are planning input, not customer research or proof of implementation.

The project rules document supplies the learning and engineering approach: understand → design → acceptance criteria → implement → test → review → document → proceed. This PRD implements the user's request for documentation; it does not authorize feature implementation, deployment, or changes to project settings. The developer implements features in small steps, explains the reasoning, and receives review before proceeding.

Companion documents: [Roadmap](ROADMAP.md), [Testing](TESTING.md), [Security and privacy](SECURITY.md), [Architecture](ARCHITECTURE.md), [Decision log](DECISIONS.md), and the existing [project rules](project_rule_doc_linkpluse.md). Companion plans describe future work, not completed checks.

## 2. Vision and positioning

**Launch promise (proposed messaging):** LinkPulse gives creators one place to organize affiliate and sponsored campaign links, share them, and prepare clear click reports. Creators can sign up themselves, start a campaign, and improve their workflow while their feedback shapes the next releases. Availability and capacity claims must be backed by launch evidence.

**Updated user decision:** Ship a public product for creators, with self-service onboarding and continuous improvement after launch. Build for audience growth from day one through measurable capacity, enforceable limits, and an architecture that can expand. Retain India-first positioning and the original 2–3 month target as planning assumptions; the near-zero development budget does not establish a public-hosting budget.

Help Indian creators organize promotional links and understand campaign attention through simple, trustworthy click reports.

LinkPulse starts as link management and campaign reporting for affiliate and sponsored-campaign micro-creators. A creator should be able to create a campaign, share short links, and review or export a clear account of recorded traffic without spreadsheets or API tools. India-first means an initial Indian creator cohort, INR pricing experiments, and dates understandable in Asia/Kolkata; it does not imply India-only visitor traffic or an India-only hosting commitment.

**Positioning hypothesis:** affordable, uncomplicated campaign reporting may be more valuable to this segment than URL shortening alone. Market demand and differentiation have not been validated. LinkPulse reports clicks, not verified people, sales, commissions, conversions, or sponsorship ROI.

## 3. Ideal customer and user pains

### Initial customer profile

An adult, India-based individual creator who personally manages recurring affiliate promotions or sponsored collaborations, primarily through Instagram, YouTube, or similar channels. Start with tech, beauty, fashion, and deal-sharing creators who have a live campaign after launch and can give weekly feedback. “Micro-creator” is a recruitment description, not a rigid follower-count eligibility rule.

Use an initial 5–10 creator research group for discovery and usability feedback; this is not an access limit on the launched product. Public signup must be available to eligible creators without manual invitations. Prefer people currently organizing links or reports manually and able to describe their workflow. Agencies, enterprise marketing teams, multi-person workspaces, and large-volume publishers are outside the initial customer profile.

### Candidate pains to validate

- Promotional links become scattered across posts, notes, and spreadsheets.
- Creators cannot easily compare attention across campaigns and placements.
- Preparing a simple report for a brand takes manual effort.
- Existing workflows may feel too complex or expensive for their reporting needs.
- Unclear analytics labels can lead creators to mistake requests for unique people or purchases.

**Problem statement:** When an individual creator runs overlapping affiliate or sponsored campaigns, they need a reliable way to organize links and summarize recorded attention by campaign and date, so they can decide what to promote and communicate results honestly.

## 4. Decisions, evidence, and assumptions

| Item | Evidence / status | Next validation |
| --- | --- | --- |
| India-first creators/influencers; affiliate and sponsored micro-creators as focus | Product direction chosen by user; not market validation | Interview target creators |
| Backend-first FastAPI, PostgreSQL, Alembic; then Next.js dashboard | User decision; backend technologies present in source | Review API contracts before dashboard work |
| Near-zero initial infrastructure budget | User constraint; reliable free deployment not established | Measure hosting and database behavior before selection |
| 2–3 month public creator launch | Public launch chosen November 1, 2026; retain original time window provisionally | Reassess public-launch work and gates weekly |
| Campaign organization and reports solve a frequent pain | Unvalidated | 5 interviews; observe 3 actual workflows |
| Creators will trust and repeatedly use a separate link tool | Unvalidated | Observe activation and second-campaign use |
| Creators will pay ₹199 or ₹499 monthly | Unvalidated pricing hypotheses | Ask about value after actual usage |
| Free infrastructure can support live campaign links reliably | Unvalidated operational assumption | Cold-start, availability, quota, and restore tests |
| Current tests pass and migrations run cleanly | Not verified in this review | Run only after confirming isolated configuration |

Interview before dashboard investment. Record consented, anonymized notes and evidence in the decision log. If fewer than 3 of 5 interviewees describe a recurring relevant pain, revisit workflow and positioning during implementation; keep public launch as the objective and avoid adding speculative scope. This is a learning threshold, not statistical proof of demand.

## 5. Current implementation baseline

| Capability | Present in inspected source | Limits / missing evidence |
| --- | --- | --- |
| Link creation | `POST /api/v1/links`; Pydantic `HttpUrl` plus destination and alias policies; generated seven-character code; optional custom alias; bounded collision retry; verified bearer token required; owner recorded; 201 response | No quota, campaign grouping, or link editing yet |
| Redirect | `GET`/`HEAD /{short_code}`; lookup; 302; HEAD not counted; missing code returns 404; lookup failure returns 503 | No active/disabled state, no abuse controls, no deep-link routing (P3) |
| Analytics | `GET /api/v1/links/{link_id}/analytics`; owner scoped; counts stored events; returns code, destination, total, creation timestamp | No date filter, daily series, or source aggregation yet |
| Data | `short_links`, `click_events`, `users`; owner reference on links; sanitized `referrer_host` plus parsed client columns; cascading relation | The auth server owns credentials and sessions in logically separated `auth_*` tables; deployments may place them in the same Supabase Postgres project; no campaigns, deletion policy, or link status yet |
| Health | `/health` and `/health/db` | The readiness check uses the injected session and returns a controlled 503 |
| Database setup | SQLAlchemy sessions/pooling; Psycopg selection; TLS required for remote hosts only; two Alembic revisions | Applied migration state, recovery, deployment, and capacity not verified |
| Tests | 191 passing tests over the guarded instance: link creation, alias, URL policy, redirect, event failure paths, HEAD, analytics, validation, deep link routing, and token plus ownership isolation | No browser test for the web application yet |
| Test configuration | Rejects DB targets outside `127.0.0.1:5433/linkpulse_test`; overrides `get_db`; rebuilds the schema from the migration chain each session; serves a local key pair to the token verifier | The auth server itself is not covered by the Python suite |

The baseline was re-inspected on November 23, 2026 after phases P1, P3 and P2, and the full suite was executed against the guarded test database: **191 tests passed**. Accounts are owned by the auth server and the API verifies its tokens (D-22). Source presence is not runtime verification for capabilities outside that run. The link engine now builds short URLs from a configured trusted origin (D-14), stores only a sanitized referrer hostname, and serves a resolved redirect even when the analytics write fails (D-17).

## 6. MVP scope and priorities

### Required for public creator launch

- Public self-service signup with email verification, secure sign-in/out, recovery, automated onboarding, and owner-only access.
- Create, list, edit destination, deactivate/reactivate, and delete own links; generated codes and simple custom aliases.
- Reliable public redirects with useful missing/disabled responses and bounded collision handling.
- One optional campaign per link; simple campaign creation, naming, and grouping.
- Owner-only total/daily recorded clicks, available referrer-domain breakdown, date filters, and campaign totals.
- Date-filtered CSV report that can be shared manually; clearly labeled limitations.
- Minimal mobile-friendly Next.js dashboard after tested API contracts.
- Input validation, rate limits, abuse reporting/manual suspension, privacy notices, retention/deletion procedures, monitoring, backups, and a restore drill.

Keep campaigns flat, one owner per account, one application codebase that can run multiple stateless instances, and one PostgreSQL database per environment. Manual support and abuse triage are acceptable for early support, but core signup and onboarding must work without operator intervention.

### Outside MVP

Teams/workspaces/roles; API keys or public developer platform; subscription billing; affiliate-network integrations; sales/commission attribution; unique-person tracking; geolocation/device fingerprinting; real-time analytics; custom domains; link-in-bio pages; QR generation; bulk imports; scheduled redirects; A/B tests; AI insights; multilingual UI; native apps; enterprise SLAs; microservices; Redis or workers without measured need.

If time slips, simplify presentation and optional onboarding guidance first; retain self-service signup, verification, and recovery. A source breakdown may be a table rather than a chart; CSV replaces PDF reporting. Changing the required feature list requires a recorded product decision. Never remove authorization, safe migrations, accurate labels, or recovery checks to meet a date.

## 7. Functional requirements and acceptance criteria

All requirements below are planned or partial; none has been verified complete in this review. **Required** means a public-launch gate. **Partial** means some underlying behavior exists in the baseline.

| ID | Requirement / status | Acceptance criteria |
| --- | --- | --- |
| FR-01 | Public signup and account lifecycle — Required, absent | Eligible creators can register without an invitation, verify email, sign in/out, and recover access without manual onboarding. Expired/reused verification and recovery tokens fail safely; duplicate registration does not disclose account existence. Unverified accounts cannot create public links. Signup, resend, and recovery limits prevent resource abuse; email delivery/retry/failure states are tested. Expired/revoked sessions fail and credentials/tokens never appear in logs. Auth/session and email-provider design are reviewed before implementation. |
| FR-02 | Ownership and authorization — Required, absent | Every management/report request requires authentication. A second account cannot read or change another owner's links, campaigns, or reports by guessing IDs. Missing and inaccessible resources return a consistent non-disclosing response; automated two-user tests cover all resource paths. |
| FR-03 | Create link — Required, partial | A valid HTTP(S) destination produces 201 and a persisted, resolvable short URL. Invalid/disallowed input produces a documented 4xx with no stored link. Returned public URL uses the trusted configured origin. Repeated submissions create separate links unless an explicit future idempotency contract is added. |
| FR-04 | Code/alias integrity — Required, partial | Generated-code collisions retry a bounded number of times using the DB uniqueness constraint; exhaustion gives a controlled error. A custom alias is 3–12 ASCII letters/digits/hyphens, normalized lowercase and checked against reserved routes. Duplicate aliases return 409; concurrent claims yield exactly one winner. Existing generated codes retain case-sensitive lookup. Deleted codes are not reassigned. |
| FR-05 | Manage links — Required, absent | Owners can paginate/list and find links by title or code, edit title/destination, deactivate/reactivate, and confirm deletion. Invalid updates do not change stored data. Deactivated or deleted links return a generic unavailable response and create no click event. Destination updates preserve code/history; reports disclose that history can span destination changes. |
| FR-06 | Public redirect — Required, partial | An active existing code returns 302 with the intended HTTP(S) Location. Unknown/unavailable codes return documented 404; GET is counted according to FR-08 and HEAD is not counted. Responses do not permanently cache an editable destination. Redirects do not expose creator analytics. |
| FR-07 | Campaign grouping — Required, absent | An owner creates/renames a campaign and assigns or removes their own link. Cross-owner assignment is rejected. Each link belongs to at most one campaign. Removing a campaign leaves its links available and ungrouped after confirmation. MVP report grouping uses current membership, explicitly labeled; historical membership attribution is out of scope. |
| FR-08 | Record click events — Required, partial | An eligible GET resolving an active link attempts one event with server UTC timestamp and link ID. Missing/disabled links and HEAD produce none. Repeat requests count separately; browser prefetch/bots can count and are disclosed. Analytics-write failure rolls back cleanly, records an operational loss signal, and still redirects if the destination was resolved; a link-lookup failure returns controlled 503. Failure paths have regression tests. |
| FR-09 | Private link analytics — Required, partial | Owner sees recorded total, zero-filled daily series, and referrer-domain counts for a selected date range. Fixtures prove totals equal daily sums and source counts equal totals, including unknown. Empty results show zero. Range boundaries use Asia/Kolkata calendar days converted to a half-open UTC interval. |
| FR-10 | Campaign report and export — Required, absent | Owner selects campaign/date range and receives totals plus per-link results using the same filters as the dashboard. CSV includes timezone, generation time, metric definition, and current-membership grouping caveat; values match the API. CSV cells are protected against spreadsheet formula injection. Export is authenticated and excludes raw visitor metadata. |
| FR-11 | Dashboard — Required, absent | Creator independently completes sign-in → campaign → link → copy → analytics → export on mobile and desktop without API tools. Loading, empty, validation, unavailable, and session-expiry states are understandable. Keyboard and screen-reader checks cover core flows. |
| FR-12 | Abuse and resource limits — Required, absent | Enforce configured creation/auth/report limits with controlled 429 responses; enforce a documented account link cap. Invalid schemes, embedded credentials, loopback/private-network literal destinations, and LinkPulse self-loop destinations are rejected. No server-side fetching of submitted URLs. Abuse contact and manual suspension procedure are tested; suspension disables redirects promptly. Rate-limit storage and proxy trust are reviewed for the chosen deployment. |
| FR-13 | Privacy, deletion, support — Required, absent | Notice explains collected data, purpose, limits, retention, and support contact before public signup. Owner can request account deletion through authenticated support; identity is verified and deletion follows NFR-01. A test account deletion is demonstrated without exposing another owner. |
| FR-14 | Operational visibility — Required, partial | Liveness and isolated DB readiness checks behave predictably under outage; readiness failures return controlled 503 without internal details. Operator can see redirect errors, event-write failures, latency, storage use, and restore results without raw destinations/tokens/visitor metadata in logs. |
| FR-15 | Public product and onboarding — Required, absent | Landing page explains creator value, recorded-click limitations, enforced free limits and privacy/terms. A new creator completes guided setup without staff assistance. FAQ covers redirects, analytics and recovery. A contact/feedback form acknowledges receipt without promising immediate resolution. |
| FR-16 | Feedback and product iteration — Required, absent | Authenticated creators can submit a bug or suggestion with optional link/campaign context; do not attach visitor data or secrets. Operator triages weekly, separates incidents from feature requests, records impact and priority, and publishes release notes. Repeated feedback is linked to a requirement/hypothesis and measured after release. |
| FR-17 | Capacity protection — Required, absent | Publish and enforce finite link, request, report and export bounds. Across at least two application instances, session checks, rate limits and alias uniqueness remain consistent. At capacity, shed new signup/create/report work in that order where safe, preserve existing valid redirects where possible, return documented 429/503 with retry guidance, and alert the operator. Rehearse overload and rollback before launch. |

Route shapes beyond the current baseline are design work, not established API contracts. Document status codes, pagination limits, maximum URL/metadata sizes, and date-range/export bounds before implementing each endpoint.

## 8. User journeys

1. **Discover and start a campaign:** creator finds public landing page → signs up → verifies email → signs in → creates campaign → adds destination and optional alias → copies short URL → opens a test visit → sees recorded click after refresh. Failure states explain invalid destination, alias conflict, verification-email delay/expiry, and delayed analytics.
2. **Share and visit:** visitor opens active short link → receives 302 → reaches destination without signing in. Unknown/disabled code shows a minimal unavailable response. A database lookup outage gives temporary unavailability; analytics write failure alone should not prevent a resolved redirect.
3. **Review collaboration:** creator selects campaign and dates → checks daily and per-link recorded clicks → sees referrer-domain/unknown breakdown → exports CSV → shares it manually with a brand. Labels explain repeated requests, bots, missing referrers, and absent sales attribution.
4. **Correct or stop promotion:** creator edits a destination or deactivates link → tests public behavior → history remains visible while disabled. Deletion requires confirmation, removes retained analytics per policy, and never makes the old code available to another account.
5. **Recover or leave:** creator uses reviewed recovery flow or contacts support → support verifies ownership → restores access or processes deletion → confirms completion and backup-expiry limits.

## 9. Nonfunctional requirements

Targets are public-launch engineering gates to measure, not current capabilities or contractual promises.

| ID | Area | Public-launch requirement and verification |
| --- | --- | --- |
| NFR-01 | Privacy | Minimize collection: no raw IP storage, fingerprinting, or visitor cookies for analytics. Store referrer hostname only; strip path/query and credentials before persistence. Do not persist raw user-agent unless a documented purpose is approved; baseline stores both raw fields and must change. Proposed retention: events 90 days; redacted operational logs 14 days; rolling backups 30 days. Validate automated expiry. Verified account-deletion requests remove live personal/link/event data within 7 days; backups expire within 30 days and restored data must reapply deletion records. Keep only non-personal code tombstones to prevent reassignment. Review applicable India privacy obligations before launch; no legal-compliance claim is made here. |
| NFR-02 | Security | HTTPS, trusted origin/proxy configuration, reviewed password/session/recovery design, secure cookie controls and CSRF protection where relevant, restricted CORS, parameterized queries, owner checks, bounded input, secret separation, dependency review, and least-privilege DB access. No unresolved critical/high-risk issue affecting public-launch paths. Test authorization and token expiry; never use real customer data in tests. |
| NFR-03 | Reliability | Proposed public-service SLO: ≥99.9% valid-link redirect availability over a rolling 30 days, measured by external 5-minute probes including cold starts and platform downtime. Record probe limitations and operational errors separately. Before public launch, demonstrate 7 days of stable staging operation (prelaunch evidence, not proof of the future 30-day production SLO), an isolated restore, and controlled DB/event failure handling. Daily backups: target RPO ≤24 hours and RTO ≤4 hours; prove these in a drill. No free-tier availability assumption. |
| NFR-04 | Analytics accuracy | Define the metric as recorded redirect requests, not unique humans or sales. Eligible persisted events count exactly once in aggregation; client repeats are separate requests. UTC storage, Asia/Kolkata display/filtering, zero-filled days, unknown referrers, current campaign membership, and retention window are explicit. No claim of perfect delivery: analytics failures may lose events; display an incident caveat when loss is known. Verify fixtures at midnight, empty ranges, and concurrent visits. |
| NFR-05 | Accessibility | Target WCAG 2.2 AA for core dashboard flows: labeled forms, visible focus, keyboard operation, contrast, responsive layouts, accessible errors, table/chart alternatives, and announced copy/status feedback. Run an automated check plus manual keyboard and screen-reader walkthrough; record remaining issues rather than claim certification. |
| NFR-06 | Performance | On the intended deployment configuration, demonstrate the launch capacity envelope in §9.1: 30-minute sustained and 5-minute burst tests with concurrent dashboard/report traffic. Redirect p95 ≤300 ms, p99 ≤1 second and valid-request error rate ≤0.1%; filtered analytics p95 ≤2 seconds for a 30-day range. Include cold starts/restarts in separate tests and availability evidence. Typical mobile dashboard usable within 3 seconds under a recorded network/device profile. Record hardware, region, dataset, concurrency, connection limits and cost. Targets are provisional engineering requirements, not measured capability. |
| NFR-07 | Cost and capacity | Stay near zero during development; choose no paid service automatically. Before public launch, document provider quotas, cold starts, database pooling, backup/export capability, domain ownership, projected storage/event volume, and a spend ceiling approved by the owner. Define alerts at 70% and 90% of applicable quotas. If free hosting cannot meet redirect/recovery gates, obtain a budget decision or delay launch. |
| NFR-08 | Maintainability | Modular FastAPI monolith, PostgreSQL, SQLAlchemy, Alembic, then Next.js/TypeScript. All schema changes use reviewed migrations. Isolated tests and CI gate merges; acceptance-critical paths have tests. Avoid blanket coverage targets as a substitute for behavior evidence. Each learning step ends with developer explanation, test evidence, review, and updated docs. |

### 9.1 Scale readiness from day one

Scale is a product requirement with testable boundaries. The following **provisional launch envelope** is a planning assumption, not a demand forecast or a claim about current code: 1,000 registered creators, 100,000 stored links, 1 million retained click events, 20 sustained redirect requests/second and 100 requests/second for a 5-minute campaign burst. Test with 20 concurrent dashboard sessions, including 5 concurrent filtered report requests, while redirects remain within NFR-06. Acquisition goals are smaller than this capacity envelope so there is operational headroom.

Before launch, prove at least 2× the sustained expected launch peak (40 redirect requests/second) for 30 minutes on a production-equivalent environment, plus the stated burst. Model volume and cost separately: 20 requests/second continuously would generate about 51.8 million monthly events, far beyond a 1-million-row fixture and likely beyond the initial budget. Document expected average traffic, retention growth, storage, indexes, backup size, email volume and cost per million redirects. The dataset and throughput fixtures are separate test dimensions, not a claim that the fixture can hold sustained traffic for 90 days. Revise capacity and cost assumptions when measurements or real demand change.

Day-one design requirements:

- Application instances hold no durable creator/session state in process or local files. Make session validity, quotas and rate limits consistent across replicas. Demonstrate two-instance operation and a rolling restart; choose shared backing only where needed.
- Separate redirect service code and queries from expensive management/report work within the monolith; bound pagination, report dates, export sizes and DB timeouts. Review indexes/query plans and total connection budgets across replicas and workers.
- Keep redirect correctness, alias uniqueness and ownership in PostgreSQL constraints/transactions. Observe event-write loss and DB pressure. Add cache, asynchronous ingestion or partitioning only when a measured trigger warrants it; record invalidation, delivery/loss, privacy and recovery semantics before adoption.
- Alert on sustained resource saturation or >70% of the tested safe envelope; plan the next increment before >90%. If redirect error rate exceeds 1% for 5 minutes, p95 exceeds 500 ms for 10 minutes, or a correctness/security defect appears, pause promotion, investigate/rollback the release, and reduce expensive management workload. Any data exposure requires immediate incident response regardless of sample size.
- Review capacity weekly after launch and before each promotional push. Expand compute/DB/indexing or introduce the smallest justified component when load tests and operational data show the bottleneck. No claim of unlimited traffic, guaranteed free operation, or millions of users until demonstrated.

### 9.2 Public launch and continuous improvement

Public access is the release goal. Pre-launch internal QA and volunteer usability sessions are preparation, not an invite-only product milestone. Keep the January 1–February 1 target provisional because public signup, email delivery, abuse prevention and growth checks add work. A go/no-go review evaluates evidence and revises the date if needed.

At launch, publish a clear creator landing page and self-service signup. Start promotion with relevant Indian creator communities and educational campaign/report examples; owner Shahil prepares these assets, and no outreach or publication is authorized by this document. Observe operations daily for the first 14 days. Promotion can increase gradually while public signup remains accessible, subject to transparent emergency capacity controls.

Review feedback weekly using impact on creator activation, repeat campaigns, reliability and operating cost. Prioritize security/correctness incidents first, onboarding failures second, then recurring value problems and feature requests. Ship small reviewed changes, publish release notes, and check the affected metric after each release. Review acquisition/activation at day 7 and retention/value at days 30, 60 and 90. Do not wait for perfect market validation to launch a safe, useful core.

## 10. Data model concepts

These are concepts for design review, not a migration specification.

| Entity | Existing / planned | Key concepts and constraints |
| --- | --- | --- |
| User | Planned | ID, login identity, credential/auth reference, status, timestamps; one individual owner, no workspace model |
| Verification / session / recovery | Planned | Expiry, single-use or revocable token representation, user association; store token hashes where applicable; choose auth design before schema |
| ShortLink | Existing; extend | ID, destination, globally unique case-sensitive code, creation timestamp; planned owner ID, title, optional campaign ID, active/deleted state and update timestamp |
| Campaign | Planned | ID, owner ID, name, timestamps; one-to-many links; enforce matching ownership |
| ClickEvent | Existing; minimize | ID, link FK, UTC timestamp; sanitized referrer domain only as needed; indexing for link/date queries after measurement |
| Code tombstone | Planned | Reserved historical code without destination or user identity; prevents reassignment after deletion |

Owner IDs must scope every query and relationship. Use database uniqueness plus handled transactions for aliases/collisions. Existing anonymous links require an explicit migration decision: do not silently grant them to a new account. Do not introduce persistent aggregate tables until raw-event query cost justifies them. Retention means lifetime metrics beyond the retained window are unavailable unless a separately reviewed aggregate design is added; label displayed totals as retained recorded clicks.

Editing a destination keeps old click history, which must be disclosed. Moving a link changes the campaign grouping of retained history in MVP; historical campaign attribution requires a future design. Decide delete/cascade/tombstone behavior and rollback strategy before changing the existing tables.

## 11. KPIs and learning plan

Early-cohort results are directional; public launch is not capped to the research group. Exclude operator/test accounts and synthetic traffic; distinguish product usage metrics from visitor click analytics. Keep metric collection minimal and disclose it. Use a weekly manual review before adding another analytics service.

| Metric | Definition | Initial hypothesis / review point |
| --- | --- | --- |
| Discovery | Target creators interviewed and observed workflows | ≥5 interviews, ≥3 workflow examples before dashboard investment |
| Acquisition | Eligible public registrations and verified accounts by acquisition source | Working hypothesis: 100 verified creator accounts in the first 30 days; measure landing → signup → verification drop-off, excluding test/abusive accounts |
| Activation | Within 7 days of verification: creates campaign + link, records a non-test visit, views analytics | ≥40% of verified accounts; show numerator/denominator |
| Repeated value | Activated creators using links for a second real campaign within 30 days | ≥25% of activated creators with a full 30-day observation window; report numerator/denominator |
| Weekly use | Creator performs management or report action in a calendar week, Asia/Kolkata | Track weekly and interview inactive users; no arbitrary scale target |
| Reporting value | Creator exports and uses a report for a real collaboration | ≥20% of activated creators export a report within 30 days; interview at least 5 about real use |
| Willingness to pay | Activated creator states a concrete plan/price preference after usage | ≥2 credible commitments to a defined paid offer; not booked revenue |
| Feedback response | Actionable reports acknowledged/triaged and resulting changes measured | Review weekly; acknowledge within 2 business days and assign disposition within 7 days; no blanket fix-time promise |
| Retention | Activated creators performing a management/report action in week 4 after activation | Proposed ≥25%; only include accounts old enough for the full window |
| Operating efficiency | Hosting/email cost per 10,000 redirects, support reports per 100 active creators, confirmed abuse per 100 verified accounts | Establish baseline in first 30 days; investigate spikes before scaling promotion |
| Operational trust | Redirect availability, p95 latency, failed event writes, support incidents | Meet NFR targets; review sustained failures before expanding promotion |

Discovery recruitment is manual and not yet completed; public acquisition will use the self-service funnel. Interview about the last actual campaign, current reporting method, effort, trusted metrics, and willingness to switch. Do not lead with a feature wishlist. If users activate but do not return, investigate usefulness before adding advanced features.

## 12. Pricing hypotheses

Initial public access is a free, bounded launch offer. Automated billing is deferred; public launch does not require a paid plan. Publish enforced limits before signup and communicate any future pricing transition before it takes effect. Test ₹0 basic access and a possible ₹199/month creator plan after users experience the reporting workflow. ₹499/month is an exploratory higher-value price anchor, not a promised tier or bundled future feature commitment. Link/report caps and retention differences remain undecided; do not sell unlimited usage on an unmeasured budget.

Validate value, expected use, and operating cost before promising prices, accepting payments, or implementing subscriptions. Branded domains and advanced reports do not become launch requirements through a pricing discussion.

## 13. Release milestones

| Period | Deliverable | Learning, test, and review gate |
| --- | --- | --- |
| Nov 1–7, 2026 | Baseline and discovery | Review PRD; interview creators; finish safe table setup and rollback isolation; developer explains why health tests do not prove DB overrides |
| Nov 8–21 | Tested link core | Create/redirect/analytics API tests; invalid inputs, collisions, failure transactions; migration upgrade on fresh test DB and recovery review |
| Nov 22–Dec 5 | Secure individual accounts | Public signup, email verification, auth/recovery, owner migration; two-user authorization tests; security design review before private data exposure |
| Dec 6–19 | Campaign/report API | Ownership-safe grouping, daily/date/source analytics, CSV; deterministic timezone/count/export tests; validate value with sample reports |
| Dec 20–Jan 2, 2027 | Minimal Next.js dashboard | End-to-end creator flow, mobile/accessibility review; use tested APIs; no dashboard expansion before core contracts pass |
| Jan 3–16 | Deployment and operational rehearsal | Provider/budget decision, isolated staging, monitoring, retention/deletion checks, load checks, backup/restore drill; fix blockers |
| Jan 17–24 | Public creator launch candidate | Stable staging observation and capacity/recovery gates; public self-service signup, help/support, and rollback readiness; expand promotion as operational evidence permits |
| Jan 25–Feb 1 | Contingency / gate recheck | Resolve blockers or revise date/scope explicitly; never release because the calendar expired |

These are capacity-dependent targets for a solo learning-first build. Discovery proceeds alongside backend work. Detailed sequencing and completion evidence belong in [ROADMAP.md](ROADMAP.md).

## 14. Public launch checklist

- [ ] Current code inventory and PRD reviewed; every required FR traced to test or documented manual evidence.
- [ ] Safe PostgreSQL isolation, migration checks, API regressions, and CI pass; failures investigated, not bypassed.
- [ ] Public signup, email verification, recovery, owner authorization, and abuse handling reviewed; no unresolved critical/high-risk public-path issue.
- [ ] A creator without operator help completes the entire mobile and desktop journey; accessibility checks recorded.
- [ ] Fixture-based totals, dates, sources, report CSV, missing data, and retention behavior agree.
- [ ] Analytics-write failure does not block an already-resolved redirect; DB lookup failure is controlled.
- [ ] Performance, 7-day staging observation, external monitoring, backup restore, and incident response meet documented gates.
- [ ] Privacy notice, retention job, deletion support, account caps, support/abuse contact, and hosting/budget decisions are ready.
- [ ] Public landing page, verified-email onboarding, published limits, help/FAQ, support and feedback paths work end to end.
- [ ] Declared capacity envelope, 2× headroom, multi-instance behavior, signup/email quotas, and growth triggers are measured; budget and overload plan are recorded.
- [ ] Owner signs off on remaining low-risk issues and records go/no-go. Public signup is open at launch; emergency admission controls are documented and communicated, not used as a permanent invitation requirement.

Launch criteria concern readiness. Retention, repeat campaigns, reporting value, and willingness to pay are assessed during the subsequent 30 days, rather than used as prelaunch readiness gates.

## 15. Risks and open decisions

| Risk / question | Response and decision deadline |
| --- | --- |
| Demand or differentiation is weak | Owner interviews creators by Nov 7; revisit positioning before dashboard work |
| Solo learning schedule exceeds capacity | Weekly scope review; preserve core trust gates and move date if needed |
| Auth/session/recovery design unsettled | Choose documented approach before Nov 22 account work; avoid custom cryptography |
| Existing anonymous links lack owners | Inspect actual data and choose explicit migration/archive policy before account migration |
| Free hosting sleeps, pauses, or lacks recoverable backups | Verify live terms and measure chosen platform in deployment phase; budget or delay decision before public launch |
| Short domain and public origin undecided | Decide domain ownership, HTTPS, reserved routes, and proxy handling before sharing real links |
| Link abuse damages domain reputation | Verified signup, signup-abuse controls, quotas, no destination fetching, visible abuse contact, manual suspension; URL validation alone cannot prove destination safety |
| Bot/prefetch traffic and missing referrers distort interpretation | Honest recorded-request labels, unknown bucket, explicit limitations; no unique-user/attribution claims |
| Event-write failure loses analytics | Prefer resolved redirect availability, count loss signals, disclose known incidents; no durable queue in MVP |
| Retention, deletion, and India privacy obligations need review | Finalize notice and legal/privacy review before public launch; retain no unnecessary visitor identifiers |
| Code/alias race and deletion reassignment | Unique constraints, concurrency tests, reserved codes/tombstones, bounded retry |
| Campaign moves or URL edits change report meaning | Label current membership and destination-history limitations; defer historical attribution |
| Capacity, link caps, rate thresholds, and exact export bounds unknown | Measure synthetic workloads; record defaults and enforce before public launch |

## 16. Immediate next learning step

Finish isolated PostgreSQL test setup before testing `POST /api/v1/links`:

1. Confirm the guarded test database target without printing credentials. Identify every code path that accesses the application engine directly.
2. Register models and create test-only tables in an isolated fixture; verify both table names. This is a learning fixture, not a replacement for migration tests.
3. Design transaction rollback isolation that still works when endpoint code calls `commit()`; demonstrate no data leakage between two tests.
4. Write the first create-link integration test: 201 response, stored destination/code, expected trusted short URL; then invalid URL with no insert.
5. Developer explains the fixture and transaction behavior; review test evidence and update the roadmap before the next feature.

Document maintenance: update requirements before changing scope; record decisions and tradeoffs; replace baseline statements only when source and verification evidence support them. Do not mark checklist items complete based on this PRD alone.

## 17. Scope update — v2 product pillars (November 22, 2026)

The owner re-scoped the product on November 22, 2026. Three pillars now define LinkPulse: **Smart Links with deep-link routing** (the differentiator), **Bio Pages**, and **expanded Analytics**. Consequences for this document:

- §6 "Outside MVP" is superseded for **link-in-bio pages** and **QR codes** (now in the v2 plan; QR codes as a post-launch fast-follow). All other exclusions stand.
- Deep-link routing, bio pages, and expanded analytics carry their own specs and gates: [PRODUCT_VISION.md](PRODUCT_VISION.md), [DEEP_LINKING_ENGINE.md](DEEP_LINKING_ENGINE.md), [BIO_PAGES.md](BIO_PAGES.md), [ANALYTICS_SPEC.md](ANALYTICS_SPEC.md), [DATABASE_SCHEMA.md](DATABASE_SCHEMA.md), [API_SPEC.md](API_SPEC.md), [FRONTEND_PLAN.md](FRONTEND_PLAN.md), [DESIGN_PLAN.md](DESIGN_PLAN.md), and the task plan [IMPLEMENTATION_PLAN_V2.md](IMPLEMENTATION_PLAN_V2.md).
- **No requirement in §7 or NFR in §9 is weakened.** Deep-link analytics inherits FR-08/09 and NFR-01/04 honesty, privacy, and failure rules; bio pages inherit FR-02 ownership and FR-12 URL policy.

## 18. Revision record

**v2.0 — November 22, 2026:** Three-pillar re-scope (deep-link smart links, bio pages, expanded analytics) per §17 and [PRODUCT_VISION.md](PRODUCT_VISION.md). v2 decisions D-2.1–D-2.6 recorded there.

**v1.1 — November 1, 2026:** User changed the objective from invite-only beta to public creator launch and feedback-led improvement, with scale readiness from day one. Added public signup/email verification, landing/onboarding, feedback and capacity protection; public acquisition/retention KPIs; measurable growth envelope and upgrade triggers. India-first focus, backend-first stack, learning-first reviews and current-code inventory remain. Numerical targets are proposals; public operating budget and exact enforced limits require decisions before launch. Product Manager review incorporated.
