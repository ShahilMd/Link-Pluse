# LinkPulse testing and review strategy

**Version:** 1.0 · **Reviewed:** November 1, 2026 · **Owner:** Shahil  
**Status:** Proposed verification plan with source inventory. No application, database, security, performance or accessibility tests were executed during document authoring.

Related: [PRD](PRD.md), [roadmap](ROADMAP.md), [architecture](ARCHITECTURE.md), [security/privacy](SECURITY.md), [decisions](DECISIONS.md), [project rules](project_rule_doc_linkpluse.md).

## 1. Purpose and release rule

Prove that a public creator can safely sign up, manage campaign links and trust the meaning of reports, while visitor redirects remain available under the declared capacity envelope. Every release-critical requirement needs relevant automated or manual evidence. A test file, coverage percentage or passing health endpoint is not proof of production readiness.

Follow the learning workflow: understand behavior → define acceptance criteria → developer implements → test → explain/review → document → proceed. Introduce tests when their feature or risk exists; do not implement a broad speculative test framework ahead of the next learning step.

## 2. Existing test baseline

| Source | What exists | What it does not establish |
| --- | --- | --- |
| `tests/test_short_code.py` | Default/custom lengths, alphanumeric output, invalid types/nonpositive values, mocked randomness | Persistence, collision handling, concurrency, route behavior or randomness guarantees |
| `tests/test_health.py` | `/health` response and content type | DB connectivity or correctness of `get_db` override |
| `tests/test_database.py` | `SELECT 1` through the test engine | Schema/migration integrity, endpoint writes or row isolation |
| `tests/conftest.py` | Test DSN guard; `get_db` dependency override and cleanup | Table setup, commit-safe rollback, direct-engine isolation or CI readiness |

Generator helper tests use lengths up to 20; database codes allow 12 characters and the current create route uses seven. Helper-length success is not proof that those lengths can be stored. Randomly generating many codes without a duplicate is not a meaningful collision-recovery test; force a collision deterministically.

## 3. Safety before any database test

The existing guard requires `127.0.0.1`, port `5433`, database `linkpulse_test`. Preserve fail-closed validation. Do not print credentials while checking configuration. A safe-looking name alone is not enough if the application has another unguarded engine path.

Current caveats:

- `app.main` is imported before the fixture guard in the supplied `conftest.py`; imports instantiate application settings and construct the application engine. Engine construction is not itself proof of a network connection, but later direct use could reach the configured application DB.
- `/health/db` uses `app.main.engine` directly, so replacing `get_db` does not isolate that endpoint.
- `alembic/env.py` imports the configured application database URL/SSL path. Current migration commands need an explicit guarded test-target design before execution; a FastAPI dependency override does not isolate Alembic.
- The supplied `docker-compose.yml` has a malformed opening and its declared port/database differ from the guarded `5433/linkpulse_test` target. Reconcile and validate the test-only Compose setup before suggesting or running startup/migration commands; do not expose embedded credentials.
- Route code calls `commit()`. A fixture that simply opens/closes a Session or rolls back only its current transaction can leave committed rows behind.

Before DB mutation, review and control settings/import order, every direct-engine path and migration target. Future startup hooks/background jobs also require test isolation. Never run destructive setup, cleanup, downgrade or load tests against production/shared development databases.

## 4. Immediate learning milestones

| Step | Developer task | Proof / review question |
| --- | --- | --- |
| T-01 | Identify all engine/config paths and guard the intended test DB before use | Which paths bypass dependency overrides? Can any startup or migration path use the application engine? |
| T-02 | Register ORM models; create tables only on the guarded isolated engine | Inspector finds `short_links` and `click_events`; model import and table fixture purpose explained |
| T-03 | Design commit-safe transaction isolation | Test A writes through endpoint `commit()`; test B sees no row. Isolation still cleans up after a failing request/test |
| T-04 | First create-link API test | Valid request gives 201 and persisted fields; invalid URL gives documented validation error and no insert |
| T-05 | Review and document before proceeding | Developer explains session/connection/outer-transaction lifecycle and override cleanup; reviewer checks failure paths |

For commit-safe fixtures, review an outer connection transaction with appropriate session/savepoint behavior against the installed SQLAlchemy version, or use a genuinely disposable per-test database strategy. Do not copy a transaction recipe without proving route commits and rollback-after-failure behavior. Table creation is a learning fixture; it does not replace Alembic verification.

## 5. Test layers and execution cadence

| Layer | Purpose | When |
| --- | --- | --- |
| Unit | Pure code/alias policy, sanitization, date boundaries, formatting | During each related step; deterministic inputs |
| PostgreSQL integration | Constraints, transactions, ownership relationships, actual SQL semantics | For each persistence feature |
| API contract | Status/body/Location, validation, authorization and failure mapping | Alongside each endpoint |
| Migration | Fresh DB upgrade and existing-data transition; supported recovery | Every schema change |
| Browser journey | Signup/verify/login → campaign/link → report/export; errors | Once dashboard exists; before release |
| Security/privacy | Cross-owner access, tokens, limits, deletion/retention, export | With relevant features; final review before launch |
| Concurrency/performance | Alias races, parallel state, headroom/burst/soak | When constraints/shared state exist; deployment review |
| Operational drill | Outage, rolling restart, overload, restore and rollback | Before launch; after material operational changes |

Run focused checks first, then relevant regression/CI gates. Repeat broader checks when code/configuration changes affect the measured behavior. No blanket requirement to rerun every expensive load/restore drill for a documentation-only edit.

## 6. Functional traceability

Every case below is planned unless evidence is recorded separately.

| Requirement | Minimum acceptance evidence |
| --- | --- |
| FR-01 public identity | No-invitation signup; verification gates; token expiry/reuse; duplicate-account privacy; logout/revocation; recovery; rate limits; email delivery/quota/failure states using a fake provider plus controlled staging checks |
| FR-02 owner access | Two creators attempt read/update/delete/group/report/export using each other's IDs; owner isolation on list and joined queries; consistent inaccessible-resource response |
| FR-03 create | 201, persisted destination/code, trusted configured short origin; disallowed/invalid input leaves no row; transaction failure does not leave partial records |
| FR-04 aliases/codes | Boundary alphabet/length, lowercase alias rules, reserved routes, generated-vs-alias collision, deterministic retry/exhaustion; simultaneous claims produce one winner and clean rollback |
| FR-05 management | Paginated owner list/search, edit validation, deactivate/reactivate, confirmed delete, no event for unavailable link, no code reassignment, destination history preserved |
| FR-06 redirect | 302 and exact normalized destination Location; tests disable automatic redirect-following; unknown/disabled/deleted 404; no permanent redirect caching; HEAD not counted |
| FR-07 campaign | Assign/remove own link, cross-owner rejection, one-campaign limit, removal leaves links ungrouped, current-membership reporting behavior |
| FR-08 events | One event attempt for eligible GET; repeat GETs separate; missing/HEAD no event; event-write failure redirects after resolved lookup and increments loss signal; lookup failure controlled 503 |
| FR-09 analytics | Known totals/daily/source fixtures, zero-filled days, unknown referrer, owner/date scope and Asia/Kolkata boundaries |
| FR-10 CSV | Same filters/totals as API/dashboard, timezone/generated-at/caveats, formula-injection defense, bounded export, authorization and no raw visitor metadata |
| FR-11 dashboard | Independent creator completes journey on mobile/desktop; loading/empty/invalid/session-expired states; keyboard/screen-reader walkthrough |
| FR-12 abuse/limits | URL policy, credentials/private literal/self-loop rejection; 429 and account caps; no server-side destination fetch; suspension propagation; spoofed proxy header review |
| FR-13 privacy/support | Notice/support path; verified deletion request, live removal and other-owner preservation; retention expiry and restored deletion replay |
| FR-14 operations | Separate liveness/readiness; DB outage mapping; redacted diagnostics; request/event loss/latency/storage/restore visibility |
| FR-15 public onboarding | Public landing explains limits/privacy/terms; verified signup without staff; setup/FAQ and contact acknowledgements |
| FR-16 feedback | Authenticated submission, safe optional context, no visitor data; weekly triage evidence and release-note/metric follow-up process |
| FR-17 capacity | Shared sessions/rate limits/quotas across two instances; parallel alias correctness; overload controls and documented retry responses; preserve valid redirects when safe |

## 7. Deterministic analytics dataset

Create synthetic fixtures with a fixed reference time rather than relying on wall-clock midnight. Include two owners, multiple campaigns, an ungrouped link, an inactive link, an edited destination, a moved link, and zero-event links.

Events should include:

- Just before, exactly at, and just after Asia/Kolkata day boundaries, stored as UTC.
- Repeated requests, known referrer hostnames, missing/invalid referrer, and data near the retention boundary.
- Selected campaign membership changes so current grouping behavior is explicit.

For each requested range, assert: total = sum of daily series = sum of source buckets; campaign total = sum of included link totals; API = CSV = dashboard presentation. Verify half-open interval boundaries, empty ranges, invalid/reversed/oversized ranges, and no other owner's events. Do not infer unique people, conversions or lossless collection from these assertions.

## 8. Migration and recovery verification

For each Alembic change:

1. Validate the migration target is an isolated disposable database independently of API fixtures.
2. Upgrade an empty database to head and inspect expected tables, constraints, indexes and revision state.
3. Exercise an existing-data transition with synthetic prior-version data, including anonymous links and ownership backfill policy where relevant.
4. Verify critical queries and owner isolation after upgrade; compare model/migration intent.
5. Test only supported downgrade paths in disposable data. A destructive downgrade is not a safe production rollback plan; document backup/restore or forward-fix requirements and compatibility before deployment.
6. Record failed/partial migration behavior and recovery rehearsal where the change warrants it.

Initial revision presence alone is not migration evidence. Production deploys need a separate reviewed procedure; this plan does not authorize a live migration.

## 9. Performance and multi-instance plan

Use production-equivalent configuration and synthetic data. Record dataset seed, app revision, deployment resources/region, process/replica counts, DB tier/pooling/connection limits, traffic generator placement and warmup. Never use public/customer destinations for load generation.

| Scenario | PRD target / evidence |
| --- | --- |
| Dataset | 1,000 creators, 100,000 links and 1 million events; separately project retention growth |
| Sustained headroom | 40 redirects/second for 30 minutes, representing 2× the 20/second expected sustained peak |
| Burst | 100 redirects/second for five minutes |
| Mixed workload | 20 dashboard sessions including five concurrent filtered reports while redirect targets hold |
| Response | Redirect p95 ≤300 ms, p99 ≤1 second, valid-request error rate ≤0.1%; 30-day analytics p95 ≤2 seconds |
| Replica/restart | Two-instance sessions/limits/alias consistency; rolling restart; cold-start effect recorded |
| Soak | Proposed additional two-hour run at forecast average load; record memory/connection growth and event/storage behavior; adjust duration through review |
| Overload | Exceed safe envelope in isolation; verify alerts, bounded queues/timeouts, admission controls and recovery without corrupting data |

Measure redirect errors separately from analytics-write losses; successful 302 responses can conceal missing events. Record both HTTP latency and database/pool pressure. A 1-million-event fixture does not prove sustained 90-day storage capacity: 20 requests/second continuously is about 51.8 million monthly events. Model average traffic and cost separately.

These are proposed gates, not results. Do not lower thresholds or hide cold starts to make a provider pass. If the budget cannot support the tested launch envelope, record a capacity/budget/date decision and update the PRD explicitly.

## 10. Reliability, privacy and accessibility gates

- **NFR-01:** prove sanitization before persistence; event/log/backup expiry; account deletion and deletion replay after restore. Review backups/log exports as well as tables.
- **NFR-02:** review auth/session/cookie/CSRF/CORS and trusted proxy decisions; negative authorization/token/limit tests; dependency/secret checks. No unresolved critical/high-risk public path issue.
- **NFR-03:** seven days of staging observation with external five-minute probes, including cold starts/outages; daily backup and isolated restore target RPO ≤24 hours, RTO ≤4 hours. This is not proof of the future ≥99.9% rolling-30-day production objective.
- **NFR-04:** deterministic analytics consistency and event-loss caveats above.
- **NFR-05:** automated accessibility scan plus manual keyboard and screen-reader checks for signup, recovery, campaign/link forms, report tables and export. Check focus, labels/errors, contrast, announcements and mobile layout against the PRD WCAG 2.2 AA target; no certification claim.
- **NFR-06–07:** measured load/latency/cold-start/cost evidence and provider/email quotas; quota alerts at 70%/90%; no free-tier assumption.
- **NFR-08:** readable code and requirement evidence; reviewed migration, tests and docs for each learning step.

## 11. CI and review proposal

No `.github` directory was present in the reviewed repository; CI is planned. Proposed gates: deterministic unit/API tests, isolated PostgreSQL integration, migration checks for schema changes, and appropriate dependency/static checks selected during foundation work. Protect secrets and avoid real email delivery in CI. Browser/accessibility smoke checks become gates when the dashboard exists. Capacity/recovery suites run before release and after relevant infrastructure/data-path changes, not on every small edit.

Review checklist for each feature:

- Which PRD IDs and creator behavior changed?
- Are successful, invalid, cross-owner, concurrent and failure paths covered where relevant?
- Can endpoint commits escape the fixture? Are mocks masking the persistence behavior being claimed?
- Are migrations, privacy/logging, performance limits and operator failure handling affected?
- Can Shahil explain the implementation and tests independently?

## 12. Evidence and go/no-go record

Store concise test/review evidence with the change or release record; avoid visitor data and credentials. Suggested fields:

| Field | Required content |
| --- | --- |
| Change | Commit/revision, date and reviewer |
| Traceability | FR/NFR IDs and acceptance behavior |
| Environment | Isolated target alias, configuration/resources, synthetic dataset |
| Execution | Relevant checks, results, manual walkthrough or load/restore report |
| Findings | Failures, unresolved risks, owner and disposition |
| Decision | Proceed, fix/retest, or revise scope/date; no implied readiness |

Public launch requires the PRD checklist to pass, owner go/no-go, known limits/help/support, safe rollback and measured capacity. Product acquisition and retention targets are evaluated after release; they are not fabricated prelaunch test evidence. Check production health daily during the first 14 days and review feedback weekly, then revise tests when real incidents or recurring feedback reveal a missing case.
