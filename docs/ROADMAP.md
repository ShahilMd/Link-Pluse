# LinkPulse — Public Launch Roadmap

**Planning baseline:** November 1, 2026 · **Owner:** Shahil · **Status:** Planned; implementation and release evidence remain to be collected.

**Target:** a public creator product between January 1 and February 1, 2027, with a readiness review around January 24. Dates are working targets for a solo, learning-first build, not commitments. A missed security, reliability, or capacity gate changes the release date or requires an explicit PRD scope decision.

Source of truth: [PRD v1.1](PRD.md). Supporting plans: [Architecture](ARCHITECTURE.md), [Testing](TESTING.md), [Security](SECURITY.md), [Decisions](DECISIONS.md), and [project rules](project_rule_doc_linkpluse.md).

## 1. Delivery objective and scope boundaries

The user-directed goal is to “launch publicly for creators and improve from feedback,” with scale readiness from day one. The initial acquisition focus is Indian affiliate and sponsored-campaign micro-creators. The initial 5–10-person research group helps discovery and usability; it is not a production access ceiling.

Launch must deliver self-service verified signup, secure individual ownership, link management and redirects, campaign organization, honest recorded-click analytics, CSV reporting, a minimal Next.js dashboard, support/feedback, and operational safeguards. Keep billing, teams, custom domains, conversion attribution, AI features, and microservices outside launch scope unless the PRD is explicitly revised.

Use FastAPI, PostgreSQL, SQLAlchemy, and Alembic first; add Next.js/TypeScript against reviewed backend contracts. Near-zero development spend is a constraint, but reliable public hosting and email costs remain an unresolved launch decision.

## 2. How to use this roadmap

- Work on one small implementation slice at a time. Each immediate task should fit roughly a 30–60-minute learning session; complex tasks must be split before starting.
- Follow: understand → design → acceptance criteria → developer implements → test → review → document → proceed.
- Shahil owns delivery, product decisions, operating budget, and release decisions. AI review supports the work; it is not a permanent staffed team or an independent approval authority.
- Mark tasks complete only after evidence is linked. A test file, document, or source function alone does not prove the behavior works.
- Review sequencing and capacity weekly. Discovery and infrastructure feasibility can run alongside backend learning without expanding the feature backlog automatically.

## 3. Current starting point

The inspected source contains link creation, public 302 redirects that synchronously commit click events, total-click analytics, health endpoints, two database entities, and an initial Alembic migration. It does not yet establish accounts/ownership, public onboarding, campaigns, link lifecycle management, filtered reports, a dashboard, abuse limits, or scalable operational behavior.

Supplied tests cover the short-code helper, `/health`, and a database connection. The guarded test target and `get_db` override are present; table setup and commit-safe transaction rollback fixtures are not present in the supplied baseline. `/health/db` accesses the application engine directly and is not isolated by overriding `get_db`.

**No tests or deployments are claimed complete by this roadmap.** Use the PRD implementation inventory for the detailed baseline.

## 4. Dependency order

```text
Test safety and rollback isolation
  → tested link engine and migrations
  → public account lifecycle and owner-safe data
  → link management, campaigns, analytics and report contracts
  → self-service dashboard and public information
  → operational rehearsal and public launch review
  → feedback-led releases and capacity expansion
```

Cross-cutting work begins early: creator discovery, authentication design, privacy decisions, provider/email feasibility, capacity modeling, and risk review. Do not wait until the deployment phase to discover that a free plan cannot support the required availability or email volume.

## 5. Milestones and evidence gates

| Milestone | Working dates | Dependencies | Deliverables and requirement references | Gate to proceed |
| --- | --- | --- | --- | --- |
| M0 — Safe learning foundation | Nov 1–7, 2026 | Reviewed baseline and rules | Guarded test configuration; test-only tables; commit-safe rollback; baseline requirement inventory; discovery plan | G0: two tests demonstrate no committed-row leakage; unsafe DB target rejected; direct-engine paths identified |
| M1 — Tested link engine | Nov 8–21 | G0 | Create/redirect/analytics integration tests; collision/error handling; trusted origin and URL policy; migration checks; CI foundation (FR-03, FR-04, FR-06, FR-08, FR-14) | G1: valid, invalid, collision, missing-link, DB failure, and analytics-write failure behavior proven; fresh migration applies in isolated PostgreSQL |
| M2 — Public accounts and ownership | Nov 22–Dec 5 | G1; auth design decision | Public signup, email verification/resend, login/logout, recovery, session expiry, owner-scoped resources, anonymous-data migration policy (FR-01, FR-02) | G2: a new creator onboards without staff; duplicate/expired/reused token and email-failure paths pass; two-user tests cover every management resource |
| M3 — Useful creator workflow | Dec 6–19 | G2 | Link edit/deactivate/delete; aliases; campaigns; daily/date/source metrics; CSV export (FR-04–FR-10) | G3: exact fixture counts/date boundaries; cross-owner assignment blocked; lifecycle behavior and CSV safety pass; sample report understandable to target creators |
| M4 — Self-service product surface | Dec 20–Jan 2, 2027 | Reviewed M3 API contracts | Next.js dashboard, landing page, onboarding/help, feedback/support intake, public limits/privacy/terms surfaces (FR-11, FR-13, FR-15, FR-16) | G4: complete mobile/desktop journey without API tools; keyboard/screen-reader walkthrough; empty/error/session-expiry states; feedback routing demonstrated |
| M5 — Public operating readiness | Jan 3–16 | G1–G4; provider/budget choices | Production-equivalent staging; email delivery limits; monitoring; account/rate quotas; retention/deletion; two-instance behavior; load/overload tests; restore drill (FR-12, FR-14, FR-17, NFR-01–08) | G5: measured capacity/cost evidence, recovery and failure checks meet PRD; staging observation begins early enough to complete seven days before release |
| M6 — Public release decision | Jan 17–24 | G0–G5 and seven-day staging evidence | Reviewed release candidate; public signup, support/abuse contacts, release notes, rollback and incident procedures; gradual promotional plan | G6: all PRD launch gates pass; no unresolved critical/high-risk public-path issue; owner records go/no-go and accepted lower risks |
| M7 — Contingency | Jan 25–Feb 1 | Any incomplete gate | Resolve blockers or revise dates/scope explicitly | The calendar alone never authorizes a release |

All milestone statuses are **planned** at this baseline. Record actual dates, commit/test references, decisions, and blockers as work occurs. M5 is a verification milestone; scale, privacy, limits, and deployment feasibility must be designed in earlier milestones.

## 6. Immediate learning backlog

Start with T-001; refine each subsequent task before implementing it. Time boxes describe intended task size, not guaranteed effort.

| Task | Small implementation/review slice | Acceptance evidence | Next dependency |
| --- | --- | --- | --- |
| T-001 | Inspect the test DB target, reconcile the malformed/mismatched Compose configuration, and identify all application-engine access paths without printing credentials | Explain why `get_db` overrides do not cover `/health/db`; record safe target requirements | T-002 |
| T-002 | Register models and create tables on the guarded test engine only | Inspector finds `short_links` and `click_events`; no application/shared DB operations | T-003 |
| T-003 | Review the transaction/savepoint approach for endpoint calls that commit | Developer can explain session/connection ownership, rollback, and fixture cleanup; review before coding | T-004 |
| T-004 | Implement commit-safe test isolation | One test commits a row; the next cannot see it; failure cleanup is demonstrated | T-005 |
| T-005 | Test the existing create-link success path | 201, persisted destination/code, expected short URL fields; no following external redirect | T-006 |
| T-006 | Test invalid create input | Documented validation response and no persisted link | T-007 |
| T-007 | Test redirect and stored event behavior | Exact 302 Location; event count changes once; missing code does not create event | T-008 |
| T-008 | Test existing analytics response against known rows | Correct total and missing-resource response; label baseline as unauthenticated until M2 | T-009 |
| T-009 | Review collisions, commit failure, and reserved routes | Agree controlled failure semantics and separate implementation slices before changing routes | M1 feature slices |

### 6.1 Backlog status (updated November 23, 2026)

T-001 through T-009 are **complete** as part of phase P0 and P1. Evidence:

- **T-001** — Compose reconciled: a `db-test` service now provides the guarded target (`127.0.0.1:5433`, database `linkpulse_test`, role `linkpulse_test`, loopback-bound). The stale `linkpulse-test-db` container had no published port and could never have served the tests; it was replaced by the Compose-managed service and its data volume was left untouched. Direct-engine path identified: `/health/db` in `app/main.py` uses the module engine and is not covered by the `get_db` override.
- **T-002 / T-003 / T-004** — The test schema is now rebuilt from the migration chain on every session, including an explicit `alembic_version` reset (D-18). Commit-safe isolation is proven by `tests/test_transaction_isolation.py`.
- **T-005 – T-008** — Create, invalid input, redirect, click recording, unknown code and analytics behavior are covered by API tests.
- **T-009** — Collisions, commit failure and reserved routes are resolved as D-15, D-17 and `app/validation.py`.

The suite stands at **191 passing tests** against the guarded database. Phase P1 additionally delivered the trusted origin (D-14), the destination and alias policies, the privacy-safe event schema (migration `20261123_02`), the redirect failure contract (D-17), and a CI workflow that runs the suite plus a migration rehearsal. Phase P3 delivered the deep link engine, and phase P2 delivered accounts and ownership through Better Auth (D-22), the `users` table and the owner reference on links (migration `20261123_04`).

Two ownership gaps remain open and belong to the M2 gate: the policy for the links that existed before accounts did (they keep a null owner and are listed for nobody), and suspension handling, which needs a shared store so it is consistent across replicas.

Before each implementation slice, agree the expected behavior and the files likely to change. Avoid combining auth, campaigns, and dashboard work in one pull request.

## 7. Cross-cutting decision deadlines

| Decision / investigation | Owner | Needed by | Evidence to record |
| --- | --- | --- | --- |
| Creator workflow and report value | Shahil | Before dashboard investment | At least 5 interviews and 3 workflow examples; anonymized findings, not invented validation |
| Auth/session/recovery and verification email design | Shahil with technical review | Before M2 implementation | Threats, token/session behavior, provider limits, failure handling, alternatives/tradeoffs |
| Existing anonymous-link ownership | Shahil | Before owner migration | Actual data assessment and explicit migration/archive policy; no arbitrary ownership grant |
| Alias namespace, reserved routes, deletion/tombstones | Shahil | Before M1/M3 related changes | Collision/concurrency and no-reassignment rules; migration and rollback implications |
| Privacy minimization and retention | Shahil | Before new analytics schema or public signup | Collection purpose, expiry/deletion design, notice and applicable privacy review needs |
| Hosting, domain, email, budget ceiling | Shahil | Investigate by M1; settle before M5 | Always-on behavior, quotas, connection limits, backup restore capability, operating costs |
| Enforced account/request/report limits | Shahil | Design before feature work; finalize before M5 gate | Capacity model, abuse model, measured defaults, user-facing limit language |

Record decisions in [DECISIONS.md](DECISIONS.md). A recommendation remains proposed until the owner accepts it; document alternatives and consequences.

## 8. Scale-readiness workstream

The PRD provisional launch envelope is 1,000 registered creators, 100,000 stored links, 1 million retained click events, 20 sustained redirects/second, and a five-minute 100 requests/second burst. Prove 2× sustained launch headroom (40 redirects/second for 30 minutes) with 20 concurrent dashboard sessions including five concurrent report requests. These are test targets, not current capacity or audience forecasts; use the PRD for latency/error targets.

| Stage | Required work | Evidence |
| --- | --- | --- |
| Foundation and link core | Keep durable state out of app processes; review transactions, indexes and bounded database work | Design review, query inspection, explicit connection/timeout budget |
| Accounts and quotas | Make session validity, rate limits and quotas consistent across replicas | Two-instance tests; no per-process enforcement loophole |
| Analytics/reporting | Bound dates, page sizes and exports; observe query plans and event growth | Synthetic-data tests; no expensive report can silently consume the redirect budget |
| Operating readiness | Sustained/burst/concurrent-workload tests, rolling restart, overload/rollback rehearsal | Test report with environment, dataset, p95/p99, errors, event loss, resource use and cost |
| Growth after launch | Weekly review and review before promotional pushes | Upgrade plan when usage exceeds 70% of safe capacity; action before 90%; measured bottleneck and next test |

Model average traffic and retention cost separately from peak throughput. Continuous 20 requests/second is approximately 51.8 million requests in 30 days; a 1-million-row test fixture does not establish 90-day retention capacity. Prefer the smallest measured improvement: query/index tuning and resource sizing, additional stateless instances where appropriate, then cache/queues/aggregates only with reviewed correctness and recovery semantics.

## 9. Definition of done for a feature

A feature is done only when:

- Its PRD requirement and acceptance criteria are clear, with no silent scope addition.
- Shahil can explain the behavior and tradeoffs; code and migration changes have been reviewed.
- Relevant isolated automated tests and necessary manual checks pass; failure paths are covered.
- Authorization, privacy, logging, resource bounds, and rollback implications are reviewed where relevant.
- Documentation and decision records match the implementation; evidence is linked and unresolved risks are explicit.

Do not substitute a coverage percentage or a “production-ready” label for behavior evidence. Do not broaden testing without a relevant risk, new change, or unresolved failure.

## 10. Public launch, rollback, and growth

Public signup is open at launch; invitation gating is not the release objective. Marketing promotion may expand gradually as operational evidence permits. Public messaging, community posts and email outreach are preparation tasks here, not authorization to publish or send messages.

Release evidence must cover the PRD checklist: self-service accounts, owner isolation, useful end-to-end workflow, analytics accuracy, abuse/privacy controls, performance, seven-day staging observation, backup restore, incident response, support/abuse contacts, and budget/capacity decisions. Assign a release identifier and record the tested environment, schema version, known limitations, rollback approach, and owner go/no-go.

Rehearse rollback before release. If redirect errors exceed 1% for five minutes, p95 exceeds 500 ms for ten minutes, or a correctness/security defect appears, pause promotion, investigate/rollback the release, and reduce expensive management workload as appropriate. Any exposure of private data triggers incident response regardless of traffic volume. Emergency registration limits should preserve existing valid redirects where safe and be communicated clearly.

The ≥99.9% rolling 30-day redirect availability objective is measured after production begins; seven days of staging checks do not prove that future SLO.

## 11. Feedback and review cadence

| Cadence | Owner activity | Outcome |
| --- | --- | --- |
| Each learning session | Verify the current slice; explain behavior and record next task | Reviewed evidence and one clear next step |
| Weekly before launch | Compare gates, blockers, capacity and decision deadlines; review discovery findings | Updated forecast; scope/date decision if needed |
| First 14 days after launch | Check signup/email funnel, redirect health, abuse, support and costs daily | Prompt incident response and small fixes |
| Weekly after launch | Triage feedback by severity, frequency, affected journey and creator value | Prioritized backlog with disposition; feedback is not automatic feature scope |
| Day 7 | Review acquisition, verification, activation and onboarding friction | Focused onboarding improvements |
| Days 30, 60, 90 | Review retained use, repeat campaigns, reporting value, willingness to pay, operating cost | Evidence-led product and capacity decisions |

Follow the PRD provisional KPI definitions and report numerators/denominators. Acknowledge actionable reports within two business days and assign disposition within seven days; do not promise every requested feature or a blanket fix time. Publish release notes and measure the affected outcome after changes.

## 12. Scope-change procedure

For a new request, record the customer problem and evidence; identify affected PRD requirements, effort, dependencies, operating cost and release risk; Shahil chooses accept, defer or reject. An accepted change updates the PRD and decision log before implementation and explicitly states which work or date moves. Security, ownership and recovery gates cannot be silently traded for a deadline.

## 13. Tracking templates

### Weekly review entry

```text
Week / date:
Current milestone and gate:
Completed evidence (links):
Unfinished work and reason:
Top blocker / owner / next action:
Decision due:
Scope or date change (PRD/decision reference):
Capacity/cost/feedback signal:
Next small learning task:
```

### Milestone evidence entry

```text
Milestone / status / actual completion date:
Requirement IDs:
Commit or release identifier:
Automated test evidence:
Manual/security/accessibility/operational evidence:
Known limitations and accepted lower risks:
Owner review and next gate:
```

This file is a plan until implementation evidence is added. Keep it aligned with the PRD rather than maintaining a conflicting second feature list.

## Visual guides

See [application and feature flows](APPLICATION_FLOWS.md) for current/planned diagrams and [backend development order](BACKEND_DEVELOPMENT_ORDER.md) for 24 dependency-ordered implementation slices and six evidence gates. The diagrams supplement this plan; they do not establish completed functionality.
