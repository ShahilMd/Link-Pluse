# LinkPulse — Product and Architecture Decision Log

**Version:** 1.0 · **Updated:** November 1, 2026 · **Owner:** Shahil

This log separates explicit product choices from proposed engineering details and unresolved questions. It records reasoning, not evidence that a feature exists. The [PRD](PRD.md) defines requirements; [ROADMAP.md](ROADMAP.md) sequences work; [ARCHITECTURE.md](ARCHITECTURE.md), [TESTING.md](TESTING.md), and [SECURITY.md](SECURITY.md) define technical and verification expectations.

## 1. How decisions are managed

| Status | Meaning |
| --- | --- |
| Accepted direction | Explicit user product/stack/budget choice; implementation may still be absent |
| Accepted target | Planning intention; requires verification and may change with capacity or scope |
| Proposed | Recommendation in the PRD; not yet an accepted commitment or measured fact |
| Open | Decision needed before a named dependent task or release gate |
| Superseded | Historical choice replaced by a later decision; retain reason and replacement link |

A decision is ready to accept when its options, consequence, affected requirements and verification method are understandable. Shahil owns acceptance. Update the PRD before implementing a change in product scope. Preserve an accepted decision's history; add a revision or replacement instead of silently rewriting its rationale.

## 2. Decision register

| ID | Status | Topic | Owner / decision gate |
| --- | --- | --- | --- |
| D-01 | Accepted direction | India-first creator audience and initial micro-creator focus | Shahil; revisit after creator evidence |
| D-02 | Accepted direction | Backend-first stack and modular growth path | Shahil; before major architecture change |
| D-03 | Accepted constraint | Near-zero development budget; public operations budget separate | Shahil; before provider commitment |
| D-04 | Accepted target | Public creator launch; January 1–February 1, 2027 provisional window | Shahil; weekly scope review and final go/no-go |
| D-05 | Proposed | Focused individual-owner launch scope | Shahil; before account/campaign implementation |
| D-06 | Proposed | Recorded-request analytics and reporting semantics | Shahil; before analytics API changes |
| D-07 | Proposed | Redirect availability when event persistence fails | Shahil; before redirect failure-path changes |
| D-08 | Open | Auth/session/recovery and anonymous-link ownership | Shahil; before Nov 22 account milestone |
| D-09 | Open | Host, email, domain, cost ceiling and recovery method | Shahil; before deployment/public sharing |
| D-10 | Proposed | Privacy retention and deletion targets | Shahil; before schema/notice and public launch |
| D-11 | Proposed | Measured launch envelope and scaling triggers | Shahil; before deployment/load gates |
| D-12 | Proposed | Free bounded public offer; billing deferred | Shahil; before public pricing/limits publication |
| D-13 | Proposed | Feedback-led release cycle and KPI hypotheses | Shahil; before public launch, then weekly |
| D-14 | Accepted target | Trusted public origin for building short URLs | Shahil; before public sharing of links |
| D-15 | Accepted target | Custom alias policy and shared short-code namespace | Shahil; before alias rollout |
| D-16 | Accepted target | Privacy-safe click event storage (raw user agent removed) | Shahil; before any new analytics collection |
| D-17 | Accepted target | Redirect failure contract (a resolved redirect is always served) | Shahil; before P1 release |
| D-18 | Accepted target | Test schema is built by the migration chain, not create_all | Shahil; before P1 release |
| D-19 | Accepted target | Deep linking only inside another app's web view | Shahil; before P3 release |
| D-20 | Accepted target | Funnel events are excluded from the click count | Shahil; before P3 release |
| D-21 | Accepted target | Platform rules are data, and an adapter is withdrawn by disabling it | Shahil; before P3 release |
| D-22 | Accepted direction | Better Auth in the web app is the identity provider; FastAPI verifies its JWTs | Shahil; before public launch |

Dates are planning gates from the PRD, not claims that work has been completed.

## 3. Decision records

### D-01 — Audience and market

**Status:** Accepted direction · **Date:** November 1, 2026

**Decision:** Start in India with creators/influencers, concentrating initial acquisition and research on affiliate and sponsored-campaign micro-creators. This is a positioning focus, not a 5–10-user access ceiling or an established demand finding.

**Options considered:** generic shortener; agency/enterprise product; creator-focused campaign workflow. **Reasoning:** creator campaign organization and reporting provide a focused workflow to investigate. **Tradeoff:** narrower initial messaging and deferred agency/team features. **Evidence gap:** pains, willingness to switch and willingness to pay remain unvalidated. **Review trigger:** discovery or retention shows weak recurring value. **References:** PRD §§2–4, FR-07–10.

### D-02 — Backend-first stack and architecture

**Status:** Accepted direction · **Date:** November 1, 2026

**Decision:** FastAPI, PostgreSQL, SQLAlchemy and Alembic first; Next.js/TypeScript dashboard after tested API contracts. Use a modular monolith that can run stateless replicas; scale readiness begins with boundaries, limits and measurements.

**Options considered:** frontend-first build; modular monolith; early microservices/cache/queue. **Reasoning:** extend the existing learning/code foundation and keep operations understandable. **Tradeoff:** separate services are deferred; the monolith still needs disciplined query, connection and transaction design. **Current evidence:** backend and initial migration exist; accounts, campaigns and dashboard do not exist in reviewed source. **Review trigger:** measured workload or deployment requirements justify another component. **References:** NFR-08; ARCHITECTURE.md.

### D-03 — Development cost constraint

**Status:** Accepted constraint · **Date:** November 1, 2026

**Decision:** Keep development spend near zero. Do not equate that constraint with proven free, reliable public hosting or permission to spend.

**Options considered:** local/free development; paid production services; entirely free public hosting. **Tradeoff:** free quotas, sleep/pausing, backup gaps and email limits may conflict with public-launch gates. **Open consequence:** choose an explicit public operating budget and tested provider plan under D-09. **Review trigger:** measured cost/availability or expected traffic exceeds plan. **References:** NFR-03, NFR-07.

### D-04 — Public launch replaces invite-only beta

**Status:** Accepted target · **Date:** November 1, 2026

**Decision:** Launch publicly for creators with self-service signup, improve through feedback, and design for audience growth from day one. The original invite-only beta objective is superseded. Retain January 1–February 1, 2027 as a provisional planning window, with a January 24 readiness review.

**Options considered:** invite-only beta; public v1; public release after a broader feature set. **Tradeoff:** public signup adds email delivery, abuse controls, self-service help and greater operational exposure. Gates can move the date; the date cannot waive security or correctness. Research with 5–10 creators remains useful preparation, not the released product's access model. **Review trigger:** weekly scope/capacity evidence; release readiness. **References:** FR-01, FR-15–17; PRD §§13–14.

### D-05 — Focused public-launch scope

**Status:** Proposed

**Proposal:** One individual owner per account; flat campaigns; one optional campaign per link; link management, reliable redirects, honest click analytics and CSV reporting. Defer teams, custom domains, billing, advanced attribution, AI and broad integrations.

**Alternatives:** launch a bare shortener; add creator-suite features; introduce workspaces early. **Reasoning:** preserve a complete campaign/report journey in a solo learning-first schedule. **Tradeoff:** narrower capabilities and manual support/abuse triage. **Evidence needed:** creator workflow interviews and complete end-to-end demonstration. **Decision gate:** before implementing account/campaign relationships. **References:** FR-02–11; PRD §6.

### D-06 — Analytics meaning and attribution

**Status:** Proposed

**Proposal:** Report retained recorded redirect requests, not unique people, sales or commissions. Store UTC timestamps; display/filter Asia/Kolkata calendar dates using half-open UTC boundaries. Use sanitized referrer hostname or unknown. Report campaigns by current link membership; preserve history when a destination changes and label the limitation.

**Alternatives:** unique-person estimation; conversion integration; historical campaign membership; real-time stream. **Reasoning:** existing data can support simple request counts without visitor fingerprinting or conversion integrations. **Tradeoff:** bots/prefetch/repeats can count, missing referrers remain unknown, and campaign moves change the grouping of retained history. **Evidence needed:** exact fixture totals, date edges, source totals and export agreement. **Review trigger:** demonstrated creator need for historical attribution or additional metrics. **References:** FR-08–10; NFR-01, NFR-04.

### D-07 — Analytics failure must not block a resolved redirect

**Status:** Proposed

**Proposal:** Once an active destination has been resolved, an event-write failure should roll back cleanly, emit a loss signal, and still return the redirect. A link-lookup failure returns controlled temporary unavailability. No durable queue is required initially.

**Alternatives:** current synchronous commit must succeed; fail-open analytics with observed loss; durable asynchronous ingestion. **Tradeoff:** availability wins over complete click delivery in this failure case; known loss must be disclosed. **Evidence needed:** transaction-state/fault-injection tests and operational alert verification. **Review trigger:** event losses or latency justify durable ingestion; document delivery, duplication, retention and recovery semantics before adding it. **References:** FR-06, FR-08, FR-14; NFR-03–04.

### D-08 — Auth/session/recovery and anonymous ownership

**Status:** Open · **Decision gate:** before account implementation, targeted Nov 22, 2026

**Questions:** application-managed versus established external auth; cookie/session/token design; verification/recovery ownership; expiry/revocation; shared session checks; operator recovery procedure; treatment of existing anonymous links.

**Options to compare:** established auth service versus established application libraries; reviewed session approaches suited to dashboard/API origins. Do not design cryptography. For anonymous data compare explicit verified ownership transfer, archive, or removal after understanding actual data; do not assign it to an arbitrary user.

**Acceptance evidence:** cost/quota/outage assessment, security design review, two-account authorization tests, verification/recovery replay/expiry tests, migration plan and rollback/recovery procedure. **Tradeoffs to record:** operational effort, provider lock-in, email reliability, privacy and recurring costs. **References:** FR-01–02; NFR-02; SECURITY.md.

### D-09 — Deployment, email, domain and recovery

**Status:** Open · **Decision gate:** before deployment rehearsal and real public link sharing

**Questions:** API/dashboard/database host; region; trusted domain/origin; email provider; quota enforcement; backup/export/restore mechanism; total connection budget; monthly cost ceiling; support/abuse contact and alert delivery.

**Options to compare:** local development plus free staging; measured always-on paid/free public configurations; domain/provider arrangements that meet recovery and availability gates. Do not choose based only on advertised free limits.

**Acceptance evidence:** current provider terms verified when choosing; cost/volume worksheet; cold-start and quota tests; launch-envelope load tests; seven-day staging observation; isolated restore drill; working alert/contact channels. **Tradeoff:** reliability/headroom versus near-zero spend. If no affordable plan meets gates, record a budget/date/capacity decision rather than claim unlimited free operation. **References:** NFR-03, NFR-06–07; FR-14, FR-17.

### D-10 — Privacy lifecycle

**Status:** Proposed · **Decision gate:** before final event schema, notices and public launch

**Proposal:** Minimize analytics to timestamp/link and sanitized referrer hostname; no raw IP/user-agent, visitor cookies or fingerprinting by default. Retain events 90 days, redacted logs 14 days, backups 30 days. Process verified live account deletion within 7 days; let backups expire within 30 days and replay deletion records after restore. Preserve only non-personal code tombstones to prevent reassignment.

**Alternatives:** longer raw retention; shorter windows; separately reviewed persistent aggregates. **Tradeoff:** privacy and cost benefits versus limited historical reporting and deletion complexity. **Open details:** feedback/support retention, deletion-record minimization, backup capabilities and applicable privacy obligations. **Evidence needed:** sanitization, expiry, deletion and restore tests; plain notice and appropriate current privacy/legal review. **References:** FR-13; NFR-01; SECURITY.md.

### D-11 — Scale envelope and upgrade triggers

**Status:** Proposed engineering hypotheses, not measured capacity

**Proposal:** Plan for 1,000 registered creators, 100,000 stored links and 1 million retained events; 20 sustained redirect requests/second; 100 requests/second for a 5-minute burst. Demonstrate 40 sustained requests/second for 30 minutes (2× headroom) with 20 dashboard sessions including 5 concurrent reports. PRD latency/error targets apply.

**Reasoning:** express scale as a testable boundary and keep acquisition goals below tested capacity. **Tradeoff:** capacity proof and operational headroom cost time and potentially money; counts and traffic are separate dimensions. At 20 requests/second continuously, monthly event volume would be roughly 51.8 million, so a 1-million-row fixture is not a complete retention/cost model.

**Alternatives:** smaller measured envelope; larger paid deployment; premature distributed components. **Evidence needed:** production-equivalent tests, query plans, connection limits, volume/cost projections, two-instance correctness and overload behavior. **Upgrade trigger:** sustained use above 70% of safe capacity; plan next increment before 90%; review weekly and before promotion. **References:** PRD §9.1; NFR-06–07; FR-17.

### D-12 — Public offer and pricing experiments

**Status:** Proposed

**Proposal:** Free, bounded public launch offer; automated billing deferred. Publish enforced limits before signup. ₹199/month and ₹499/month remain pricing hypotheses, not accepted prices or promised bundles.

**Options:** paid launch; free public offer; perpetual unlimited free use. **Tradeoff:** public feedback without billing complexity, but operating costs remain the owner's responsibility. **Evidence needed:** meaningful creator usage, willingness-to-pay conversations, usage cost and clear future transition communication. **Review trigger:** value and unit-cost evidence support a defined paid offer. **References:** PRD §12; NFR-07.

### D-13 — Feedback and success measurement

**Status:** Proposed

**Proposal:** Public feedback/support entry, weekly triage and small reviewed releases. Prioritize security/correctness, onboarding failures and repeated creator value problems. Track verification/activation, second-campaign use, week-4 retention, report usage, support/abuse burden and cost.

**Hypotheses:** 100 verified creators in 30 days; 40% seven-day activation; 25% second-campaign and week-4 retention; 20% report export among activated creators. These are not readiness gates or validated forecasts. Use eligible denominators and observation windows.

**Tradeoff:** disciplined learning and fewer speculative features; support/triage time competes with implementation. **Evidence needed:** measurable funnel events with privacy minimization; feedback dispositions and post-release metric review. **Review cadence:** daily operations for first 14 days; product reviews at days 7, 30, 60 and 90. **References:** FR-15–16; PRD §11.

### D-14 — Trusted public origin for short URLs

**Status:** Accepted target · **Date:** November 23, 2026

**Decision:** Short URLs are built from a configured `PUBLIC_BASE_URL`. The request host is used only as a development fallback when the setting is absent. A forged `Host` header can therefore never make the API hand out links that point at another domain.

**Options considered:** keep deriving the URL from the request (baseline); always require configuration; derive from `X-Forwarded-Host`. **Reasoning:** request-derived origins are attacker-controllable and become a link-poisoning vector once links are shared publicly. **Tradeoff:** production must set one environment variable, and tests must pin it. **Verification evidence:** `tests/test_create_link.py::test_short_url_uses_trusted_origin_not_request_host` sends `Host: attacker.example` and asserts the short URL still uses the configured origin. **Review trigger:** multi-host deployment or a dedicated link domain. **References:** FR-03, NFR-02.

### D-15 — Custom alias policy and shared short-code namespace

**Status:** Accepted target · **Date:** November 23, 2026

**Decision:** Aliases are optional on creation, 3–12 characters, lowercase letters, digits and hyphens, normalized to lowercase, rejected when they collide with a reserved route name, and stored in the same namespace as generated codes. Duplicate aliases return 409. Generated codes keep case-sensitive lookup.

**Options considered:** a separate alias table; a separate namespace; no aliases. **Reasoning:** one namespace keeps the unique constraint and the lookup path simple, and the reserved list prevents a link from shadowing a system route. **Tradeoff:** a lowercase alias cannot be reached by an uppercase code lookup. **Verification evidence:** alias creation, normalization, reserved-word rejection, conflict and invalid-input tests in `tests/test_create_link.py`. **Review trigger:** a custom domain scheme that needs a second namespace. **References:** FR-04, FR-12.

### D-16 — Privacy-safe click event storage

**Status:** Accepted target · **Date:** November 23, 2026

**Decision:** The raw `referrer` and `user_agent` columns are replaced by a sanitized `referrer_host` plus the parsed client facts the v2 analytics model needs. The raw user agent is dropped entirely and never stored again. Parsed fields are populated by the deep-link engine work.

**Options considered:** keep raw strings and parse on read; hash the user agent; store parsed fields only. **Reasoning:** the PRD requires that the baseline's raw storage change, and parsed fields are needed for source-app and device reporting. **Tradeoff:** historic rows keep a best-effort referrer hostname only; richer historic analysis is not possible. **Verification evidence:** migration `20261123_02` upgrades and downgrades cleanly; `tests/test_redirect.py::test_referrer_is_stored_as_hostname_only` proves only the hostname is persisted. **Review trigger:** a documented purpose that would require raw client strings. **References:** NFR-01, DATABASE_SCHEMA.md.

### D-17 — Redirect failure contract

**Status:** Accepted target · **Date:** November 23, 2026

**Decision:** A resolved redirect is always served. If the click event cannot be written, the event is lost, the loss is logged, and the redirect still returns 302. If the lookup itself fails, no destination is known, so the response is a controlled 503. HEAD is supported and never counted.

**Options considered:** block on analytics; queue events; fail the redirect. **Reasoning:** a creator's link must keep working when reporting has a problem; the lookup failure is different because no destination was resolved. **Tradeoff:** analytics can lose events, so counts are recorded requests, not guaranteed delivery. **Verification evidence:** `tests/test_redirect.py::test_redirect_still_works_when_analytics_write_fails` and `::test_redirect_returns_503_when_lookup_fails`. **References:** FR-06, FR-08; resolves D-07.

### D-18 — Test schema is built by the migration chain

**Status:** Accepted target · **Date:** November 23, 2026

**Decision:** The test database is rebuilt from the Alembic chain on every session instead of `create_all`. The version stamp is cleared first, because it is not part of the model metadata.

**Options considered:** keep `create_all`; run migrations once manually; rebuild from migrations per session. **Reasoning:** testing against the migrated schema proves the migrations apply on a fresh database and keeps the models honest. **Tradeoff:** a session start is slightly slower. **Verification evidence:** the suite passes after a full rebuild, and CI rehearses upgrade, downgrade and upgrade. **Review trigger:** a migration that cannot run on a fresh database. **References:** ROADMAP G1, DATABASE_SCHEMA.md §3.

### D-19 — Deep linking only inside another app's web view

**Status:** Accepted target · **Date:** November 23, 2026

**Decision:** A tap is routed into the destination app only when it happened inside another app's web view (a detected source app, or an embedded Android web view). Android receives an `intent://` redirect that escapes the web view; iOS receives an interstitial that attempts the app scheme and offers a manual button. Every other context, including an ordinary mobile browser, receives a plain redirect.

**Options considered:** always route to the app; never route; route only inside web views. **Reasoning:** in an ordinary browser the destination URL already opens the right app through Universal Links and App Links. Replacing that with an intent URL or an interstitial would be slower and would break the platforms' own attribution. The web view is the only context where the platform links do not work, because the operating system never gets to route the URL. **Tradeoff:** platforms without universal or app link support stay in the browser outside a web view, and the iOS experience still depends on the user accepting the system prompt. **Verification evidence:** `tests/test_deeplink_redirect.py` covers the Android intent, the iOS interstitial, the ordinary mobile browser and the desktop browser. **Review trigger:** a platform that blocks universal links, or creator feedback that the interstitial appears too often. **References:** DEEP_LINKING_ENGINE.md §2, PRODUCT_VISION.md.

### D-20 — Funnel events are excluded from the click count

**Status:** Accepted target · **Date:** November 23, 2026

**Decision:** The interstitial sends a beacon reporting `interstitial_tap` or `web_fallback`. Those events are stored so the deep link funnel can be measured, but they never increase the click count a creator sees. A click is an event whose action is `none`, `android_intent` or `ios_interstitial`.

**Options considered:** count every event; keep funnel events in a separate table; exclude them from the headline metric. **Reasoning:** the interstitial tap is the second half of one visit, so counting both halves would inflate every iOS tap. **Tradeoff:** a creator who opens the interstitial and leaves counts as one click, which is the intended meaning. **Verification evidence:** `tests/test_deeplink_redirect.py::test_beacon_does_not_increase_the_click_count`. **References:** ANALYTICS_SPEC.md §2.1.

### D-21 — Platform rules are data and can be withdrawn without a release

**Status:** Accepted target · **Date:** November 23, 2026

**Decision:** The platform adapters live in `app/deeplink/adapters.json` and are validated on load. An adapter only participates while `enabled` is true, so a scheme that a third party app changes can be withdrawn by editing data. Facebook ships disabled because `fb://` needs a numeric page id that a vanity URL does not provide.

**Options considered:** hard coded adapters; a database table with an admin UI; a checked-in registry. **Reasoning:** third party apps change schemes without notice, so the rules must ship faster than a release cycle, and the registry is small enough to review in a pull request. **Tradeoff:** rules still travel with a deployment; a database table with an admin UI remains the right answer if the rules start changing faster than releases. **Verification evidence:** `tests/test_deeplink_classify.py` loads and validates the registry, checks for duplicate platforms, and proves a disabled adapter never matches. **Review trigger:** more frequent scheme changes than the release cycle, or a need for a support tool to disable a rule. **References:** DEEP_LINKING_ENGINE.md §3.

### D-22 — Better Auth owns identity, the API verifies its tokens

**Status:** Accepted direction · **Date:** November 23, 2026

**Decision:** Identity is owned by Better Auth, running inside the web application. It holds credentials, sessions, verification and recovery, and issues short lived JWTs signed with an RS256 key pair. The FastAPI service stays a resource API: it fetches the public keys from the auth server's JWKS endpoint, verifies the bearer token, and owns everything else (links, campaigns, pages, analytics). The browser never sends the session cookie to the API; the web application fetches the token server side and forwards it as `Authorization: Bearer`.

**Options considered:** implement auth inside FastAPI; use Better Auth as a separate Node service; use Better Auth inside the web app. **Reasoning:** Better Auth is a reviewed library and building credentials by hand is the wrong trade. A separate Node service would be a third runtime to deploy and monitor, which does not fit the near-zero operating budget. Inside the web app keeps one Node process and one Postgres instance, and the two databases (`linkpulse_auth` and the API database) stay separate. **Tradeoffs:** the API depends on the auth server for sign in, but not for request handling: the key set is cached, so an auth outage does not stop valid redirects and only affects new sign ins. The API fails closed when the auth settings are missing. A local table mirrors the account so foreign keys can point at an owner, which means one extra write on the first request of a session. **Verification evidence:** the end to end run in the P2 milestone: sign up, email verification, sign in, token issue, link creation through the API, owner scoped listing, and a second creator receiving 404 for another creator's link. **Review trigger:** a second API client that needs tokens, a need for social sign on, or a decision to make the API the only backend. **References:** FR-01, FR-02, NFR-02, SECURITY.md §5.

### D-23 — A bio username is a case-insensitive claim decided by the database

**Status:** Accepted target · **Date:** November 24, 2026

**Decision:** `bio_profiles.username` is a `citext` unique column, normalized to lowercase by the API, with pattern `^[a-z0-9_.]{3,30}$` and a reserved list that starts from the existing short-code reserved words and adds the paths the product is expected to grow into. Availability is advisory only; the unique constraint decides the winner of a race and the loser receives `409 username_taken`. A creator may rename their page; the old name is released. A page and its username may only be created or published by a verified account.

**Options considered:** unique index on a plain `varchar` with an application pre-check; a separate `usernames` table; `citext` with a unique index. **Reasoning:** the pre-check is a race and the database has to be the arbiter anyway, so one enforced constraint is simpler than two sources of truth. `citext` makes `@Shahil` and `@shahil` the same address without an expression index that every writer must remember. **Tradeoffs:** the `citext` extension is a deployment dependency (created by the migration, kept by the downgrade); reserved words are enforced in the application, not by a constraint, so a new system route needs the list updated in the same change. **Verification evidence:** `tests/test_bio_profile.py` covers reserved and invalid names, the 409 for another creator, the rename conflict, owner-scoped reads, and a two-thread claim that yields exactly one `201` and one `409`. **Review trigger:** usernames moving under a path other than `/@username`, or a need for per-plan username reservation. **References:** BIO_PAGES.md §2.1, DATABASE_SCHEMA.md §2 invariant 2.

### D-24 — A profile save only changes the fields the creator sent

**Status:** Accepted target · **Date:** November 24, 2026

**Decision:** `PUT /bio/profile` creates the page on the first call and updates it afterwards. Fields absent from the request keep their stored value; a field sent as JSON `null` clears it. `username` is required only for the creating call.

**Options considered:** strict `PUT` that replaces the whole document; `PATCH` only; create-or-update with per-field semantics. **Reasoning:** the editor is an explicit-save form that may hold a subset of the profile, and a genuine replace lets a stale second tab blank a field the creator never touched. **Tradeoffs:** the method is `PUT` but the semantics are partial, which is documented in API_SPEC §6 rather than implied. **Verification evidence:** `tests/test_bio_profile.py` covers an omitted field keeping its value and an explicit `null` clearing one. **Review trigger:** a client that needs a true replace, at which point a `PUT`/`PATCH` split is the honest fix. **References:** BIO_PAGES.md §5.

### D-25 — A page's block invariants are enforced by the database, not only by the API

**Status:** Accepted target · **Date:** November 25, 2026

**Decision:** Three invariants live in Postgres rather than in Python: a block never carries both `url` and `short_link_id` (CHECK), a page holds at most one `social_icons` row per page (partial unique index), and a `smart_link_ref` block whose reference is nulled by `ON DELETE SET NULL` is hidden by a `BEFORE UPDATE` trigger. The dense `0..n-1` order is maintained in the API, under a `SELECT … FOR UPDATE` on the page row that serializes appends, reorders and deletes.

**Options considered:** enforce everything in the request handler; enforce everything in the database; split by who can break the rule. **Reasoning:** the API is not the only writer. A smart link is deleted by a cascade or a future retention job, and a reference is nulled by the foreign key itself — the block must hide in that same write or it renders as a dead button. The social row is a per-page uniqueness rule, and two concurrent creates would both pass an application check. The order, by contrast, is a request-level concern with no cross-table dependencies, and a unique `(profile_id, sort_order)` constraint would make every renumber a deferred-constraint puzzle for no benefit. **Tradeoffs:** the trigger is logic that lives outside the codebase's Python, so it is documented here and in DATABASE_SCHEMA §1; a future change to block types must consider it. The page row lock serializes block writes for one page, which is the correct granularity — different creators never contend. **Verification evidence:** `tests/test_bio_blocks.py` covers the 409 for a second social row, an integration test that a raw duplicate insert is rejected by the index, the auto-hide after a raw smart-link delete, the dense order after delete, and a two-thread reorder that leaves exactly `[0, 1, 2, 3]`. **Review trigger:** block writes showing contention on the page row at realistic page sizes, or a need to reorder without rewriting the whole list. **References:** BIO_PAGES.md §2.2 and §8, DATABASE_SCHEMA.md §1.

### D-26 — Theme presets are data, and the plan is enforced on write

**Status:** Accepted target · **Date:** November 25, 2026

**Decision:** The ten presets from DESIGN_PLAN.md §5 live as frozen dataclasses in `app/themes.py` and reach the client through `GET /api/v1/bio/themes` and a committed JSON Schema (`web/src/lib/theme.schema.json`). A theme is validated in three steps on every write: the shape (Pydantic, or the zod mirror in the editor), the plan (free = four presets, no overrides; paid = all ten plus overrides → `403`), then contrast (text on each background stop and button label on its background must reach 4.5:1 → `422`). Reads are never gated, so a page keeps rendering after a downgrade.

**Options considered:** gate in the editor only; gate in the API only; gate in both from one schema. **Reasoning:** a UI-only gate is not a gate, and a hand-copied client validator drifts the moment a preset changes. The Pydantic model is exported rather than duplicated, the zod mirror reads the preset enum, token enums and hex pattern out of that document, and a pytest test fails when the committed artifact is stale. Contrast is checked on the **resolved** theme, so an override that quietly makes a preset unreadable is refused even though the preset itself passes.

**Tradeoffs:** the free/paid line now lives in code (`PAID_PLANS`, `FREE_PRESET_IDS`) rather than in the billing system, so a plan rename must touch it; `image` and `animated` backgrounds from BIO_PAGES.md §3.1 are **not** accepted in v1 (they need storage and a motion budget) and answer `422` until a later decision. The zod mirror is a module (`web/src/lib/theme-schema.ts`) rather than a `packages/theme-schema` workspace package because the web app has exactly one consumer today; the move is mechanical when a second one appears. **Verification evidence:** `tests/test_bio_themes.py` recomputes the AA ratio for all ten presets, proves the free set is the design's four, covers `403` for a paid preset and for overrides on free, `422` for an unknown preset/token/colour/gradient and for a contrast-breaking override, the stored round trip, and the schema drift guard; `pnpm typecheck` compiles the zod mirror. **Review trigger:** a second client needing the theme shape, a preset edit that fails the AA gate, or a pricing change that moves a preset between tiers. **References:** BIO_PAGES.md §3, DESIGN_PLAN.md §5, API_SPEC.md §6.

## 4. Next decisions in order
1. Confirm table setup and commit-safe rollback isolation before database API tests; this is the immediate learning step, not a production feature decision.
2. Review core transaction/failure handling and analytics meaning before expanding link behavior.
3. Resolve D-08 before accounts; finalize D-05 owner/campaign scope and anonymous-data migration.
4. Resolve privacy schema/policy details under D-10 before collecting new data.
5. Resolve D-09 and validate/revise D-11 before public launch. Publish actual limits under D-12.
6. Activate D-13's feedback and metric review when the public journey is ready.

## 5. Template for a new decision

```markdown
### D-XX — Short decision title

Status: Proposed | Open | Accepted direction | Accepted target | Superseded
Date:
Owner:
Decision gate / deadline:
Problem and evidence:
Options considered:
Choice or proposal:
Reasoning:
Tradeoffs and consequences:
Affected PRD requirement IDs / documents:
Verification evidence:
Review trigger:
Supersedes / superseded by:
```

Record actual evidence links when work is reviewed. Do not mark a control, capacity figure, KPI or price accepted merely because a document contains it.
