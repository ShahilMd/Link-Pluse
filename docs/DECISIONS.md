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
| D-30 | Accepted direction | Landing-page motion is isolated from the product shell and redirect service | Shahil; before changing landing motion |
| D-31 | Superseded by D-37 | Auth entry screens use the landing palette without repointing dashboard tokens | Shahil; before changing auth visual identity |
| D-32 | Accepted direction | Google button always visible; credentials gate only the Better Auth provider | Shahil; before adding GOOGLE_CLIENT_ID/SECRET |
| D-33 | Accepted direction | Dashboard overview consumes only implemented resource APIs and shadcn primitives | Shahil; before expanding dashboard scope |
| D-34 | Accepted | Better Auth uses the configured Supabase Postgres project with auth_* table ownership | Shahil; before auth migration |
| D-35 | Superseded by D-37 | Dashboard uses the product's black-and-green visual system, dark-first | Shahil; before dashboard visual changes |
| D-36 | Superseded by D-37 | Orange `#F07814` replaces brand-green accents; semantic success stays green | Shahil; before changing brand accent |
| D-37 | Accepted direction | Slite-inspired warm-paper system; Garnett preferred, coral `#F67748` accent | Shahil; before changing website visual system |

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

**Options considered:** implement auth inside FastAPI; use Better Auth as a separate Node service; use Better Auth inside the web app. **Reasoning:** Better Auth is a reviewed library and building credentials by hand is the wrong trade. A separate Node service would be a third runtime to deploy and monitor, which does not fit the near-zero operating budget. Inside the web app keeps one Node process and one Postgres project; auth tables remain logically separated from resource tables by ownership and naming. **Tradeoffs:** the API depends on the auth server for sign in, but not for request handling: the key set is cached, so an auth outage does not stop valid redirects and only affects new sign ins. The API fails closed when the auth settings are missing. A local table mirrors the account so foreign keys can point at an owner, which means one extra write on the first request of a session. **Verification evidence:** the end to end run in the P2 milestone: sign up, email verification, sign in, token issue, link creation through the API, owner scoped listing, and a second creator receiving 404 for another creator's link. **Review trigger:** a second API client that needs tokens, a need for social sign on, or a decision to make the API the only backend. **References:** FR-01, FR-02, NFR-02, SECURITY.md §5, D-34.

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

**Decision:** The ten presets from DESIGN_PLAN.md §5 live as frozen dataclasses in `app/themes.py` and reach the client through `GET /api/v1/bio/themes` and a committed JSON Schema (`schemas/bio-theme.schema.json`). A theme is validated in three steps on every write: the shape (Pydantic, or the zod mirror in the editor), the plan (free = four presets, no overrides; paid = all ten plus overrides → `403`), then contrast (text on each background stop and button label on its background must reach 4.5:1 → `422`). Reads are never gated, so a page keeps rendering after a downgrade.

**Options considered:** gate in the editor only; gate in the API only; gate in both from one schema. **Reasoning:** a UI-only gate is not a gate, and a hand-copied client validator drifts the moment a preset changes. The Pydantic model is exported rather than duplicated, the zod mirror reads the preset enum, token enums and hex pattern out of that document, and a pytest test fails when the committed artifact is stale. Contrast is checked on the **resolved** theme, so an override that quietly makes a preset unreadable is refused even though the preset itself passes.

**Tradeoffs:** the free/paid line now lives in code (`PAID_PLANS`, `FREE_PRESET_IDS`) rather than in the billing system, so a plan rename must touch it; `image` and `animated` backgrounds from BIO_PAGES.md §3.1 are **not** accepted in v1 (they need storage and a motion budget) and answer `422` until a later decision. The zod mirror is a module (`web/src/lib/theme-schema.ts`) rather than a `packages/theme-schema` workspace package because the web app has exactly one consumer today; the move is mechanical when a second one appears. **Verification evidence:** `tests/test_bio_themes.py` recomputes the AA ratio for all ten presets, proves the free set is the design's four, covers `403` for a paid preset and for overrides on free, `422` for an unknown preset/token/colour/gradient and for a contrast-breaking override, the stored round trip, and the schema drift guard; `pnpm typecheck` compiles the zod mirror. **Review trigger:** a second client needing the theme shape, a preset edit that fails the AA gate, or a pricing change that moves a preset between tiers. **References:** BIO_PAGES.md §3, DESIGN_PLAN.md §5, API_SPEC.md §6.

### D-27 — Google sign in is a Better Auth social provider, and the API stays a verifier

**Status:** Accepted · **Date:** November 25, 2026

**Decision:** Google sign in is configured as a Better Auth `socialProviders.google` entry in the web app. The browser starts the flow with `authClient.signIn.social({provider: "google"})`, Better Auth performs the authorization-code exchange with PKCE (S256), creates or links the `auth_user`/`auth_account` rows, sets its own session cookie, and issues the same 15 minute RS256 JWT the resource API already verifies. No FastAPI code, table or migration changes: a Google creator becomes an ordinary `auth_user` row, mirrored locally by `_sync_user` on the first API call. The provider is registered only when `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` are both present, so a checkout without a Google project still boots. (Button visibility was part of this decision until D-32 superseded it: the button now renders regardless, and only the provider stays credential-gated.)

**Options considered:** a FastAPI-side OAuth flow; a separate auth service; Better Auth's provider (chosen). **Reasoning:** D-22 already made Better Auth the only place a credential exists, and its Google provider is a reviewed implementation of the code exchange, state, PKCE and account linking. Building the flow in FastAPI would put a second token issuer and a second session model in the project, and would make the API hold provider tokens it has no use for. **Tradeoffs:** account linking uses the security-conservative rule — a Google identity attaches to an existing password account only when that account already verified its email (`requireLocalEmailVerified`), otherwise the callback redirects with `account_not_linked` and the creator is told to sign in with the password first. A brand new Google user is created directly, verified, without seeing the verification email, because Google asserts the address; that is the intended meaning of "verified" here. Provider access and refresh tokens are stored by Better Auth in `auth_account` but nothing reads them, so no Google API is called and no Google scope beyond `openid email profile` is requested. The production Google project still needs its OAuth consent screen verified and the deployed callback URI registered. **Verification evidence:** with temporary credentials, `POST /api/auth/sign-in/social` returned an `accounts.google.com` authorization URL carrying `code_challenge_method=S256`, `prompt=select_account`, the `openid email profile` scopes and `redirect_uri=http://localhost:3000/api/auth/callback/google`; the login and sign up pages rendered the button with credentials and omitted it without; `?error=account_not_linked` rendered the mapped sentence; `pnpm typecheck` is clean. **Review trigger:** a second social provider, a need to call a Google API (which would require storing and refreshing tokens deliberately), or a support case where linking to an unverified local account is required. **References:** D-22, SECURITY.md §5, API_SPEC.md §2, FRONTEND_PLAN.md §2.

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

### D-28 — Public bio page views are counted by a client beacon, not by the SSR read

**Status:** Accepted direction  
**Date:** November 26, 2026  
**Owner:** Shahil  
**Problem and evidence:** `GET /api/v1/public/bio/{username}` is fetched by Next.js SSR with a 60-second edge cache (FRONTEND_PLAN.md §8). If the read itself wrote a `page_view`, cache hits would undercount visitors and cached paints would show fewer views than the creator expects. A request from Next.js also carries Node's `undici` user agent unless explicitly forwarded, which would mark every view as a bot.

**Options considered:**
1. Make the page fully dynamic (no cache) and forward the visitor's UA and geo headers from Next.js to the API. Rejected: it disables the ISR cache in FRONTEND_PLAN.md and forces every view to pay for an API round-trip that could otherwise have been served from the edge.
2. Cache the SSR result and count views with a small client beacon after the page paints. Accepted.

**Choice or proposal:** The public endpoint is read-only and cacheable. The `BioBeacon` client component sends `POST /api/v1/public/bio/{username}/page-view` once after mount and delegates `block-click` events from any `[data-lp-block-id]` element. Both endpoints share a per-process `BIO_EVENT_LIMITER`, parse the visitor's UA through the existing `classify_client`, and store only parsed facts plus `is_bot`.

**Reasoning:** This matches the design in ANALYTICS_SPEC.md (bots excluded from headline metrics), keeps the edge cache honest, and uses the same classification path as the redirect pipeline. A page without JavaScript still renders and all links work; it simply does not record a view, which is also the correct treatment for most crawlers.

**Tradeoffs and consequences:** JavaScript-disabled humans are not counted. Ad blockers that block `fetch` may suppress the beacon, but the same-origin CORS setup and use of `keepalive` with a plain `POST` make it robust. The beacon is cross-origin, so the API enables CORS only for `BIO_EVENT_ORIGINS` with `POST` and `Content-Type`, no credentials. The per-process limiter must move to a shared store before multiple replicas.

**Affected PRD requirement IDs / documents:** NFR-01, FR-17; API_SPEC.md §7, BIO_PAGES.md §6, FRONTEND_PLAN.md §8.

**Verification evidence:** Dev-server check of `/@demo_creator`: 200 HTML with blocks; `page_view` row with `device_type=mobile`, `os=ios`, `source_app=instagram`, `country=IN`, `is_bot=false`; `block_click` row with the correct `block_id`; CORS preflight returned `Access-Control-Allow-Origin: http://localhost:3000`. Tests: `tests/test_public_bio.py`.

### D-29 — The canonical bio address is `/@username`, the renderer is `u/[username]`, and middleware joins them

**Status:** Accepted direction  
**Date:** November 26, 2026  
**Owner:** Shahil  
**Problem and evidence:** BIO_PAGES.md §4 wants `/@username` as the canonical address. Next.js App Router cannot use `@` as the first character of a folder name because `@` is the parallel-route prefix.

**Options considered:**
1. Use `u/[username]` as the public URL and drop `/@`. Rejected: it reintroduces the namespace-confusion problem `@` was chosen to avoid.
2. Route file at `u/[username]` and a `src/middleware.ts` rewrite that preserves `/@username` in the browser address bar. Accepted.
3. Route file at `@(username)` or another escaping trick. Rejected: non-obvious, unsupported, and hard to maintain.

**Choice or proposal:** Keep `web/src/app/u/[username]/page.tsx` as the renderer. `web/src/middleware.ts` matches `/@:username`, 301s uppercase names to lowercase, and rewrites the request to `/u/{username}` internally without changing the visible URL.

**Reasoning:** The visitor sees the canonical address, share cards use it, and the implementation stays idiomatic Next.js.

**Tradeoffs and consequences:** A direct visit to `/u/username` is technically reachable; it is not linked anywhere and the `alternates.canonical` meta tag points to `/@username`. A future enhancement can redirect `/u/*` to `/@*` if needed, but that risks a loop if the middleware already rewrote the request.

**Affected PRD requirement IDs / documents:** BIO_PAGES.md §4, FRONTEND_PLAN.md §8, API_SPEC.md §7.

**Verification evidence:** `curl -I http://localhost:3000/@demo_creator` returned `x-middleware-rewrite: /u/demo_creator` and a 200 body; `curl -I http://localhost:3000/@DEMO_CREATOR` returned 301 `location: /u/demo_creator`.

### D-30 — Landing-page motion stays scoped to the marketing surface

**Status:** Superseded by D-37 · **Date:** November 27, 2026

**Decision:** The landing page may use Lenis for wheel-based smooth scrolling and Matter.js for its falling-tag illustration. Its tokens, fonts and motion CSS live under `.lp` in `web/src/app/landing.css`; the effects do not change the dashboard, bio-page theme system or FastAPI redirect/interstitial path. The motion is disabled for `prefers-reduced-motion: reduce`.

**Options considered:** CSS-only scroll and tag motion; Lenis plus Matter.js; moving the effect into a WebGL scene. The selected pair reproduces the reference's scroll feel and collision behavior without introducing a rendering context or coupling it to product surfaces.

**Tradeoffs and consequences:** Two browser dependencies add weight to the web app, and Matter.js is loaded only by the landing funnel. The nav, FAQ, palette and fallback content remain usable without the physics effect. The `@username` field validates a candidate and leads to sign-up; it does not reserve or persist the username because claiming requires an authenticated bio-page flow, which is not implemented in the landing page.

**Affected documents:** FRONTEND_PLAN.md, LANDING_PAGE.md.

**Verification evidence:** `pnpm typecheck` and `pnpm build` pass. Chromium captures at 1440×900 cover the hero, route, steps and FAQ; a 390×844 reduced-motion capture covers the mobile layout. In the connected browser, a valid page name enabled the sign-up action, and the FAQ opened with Enter. Its console had no page errors. The isolated capture runner reports a hydration-attribute mismatch because it injects `style="caret-color:transparent"` into text fields to suppress the screenshot caret; this is a capture-environment limitation, not a mismatch observed in the connected browser. The design-skill gate returned `GATE: ERROR`: its standalone checks could not find Chrome, and the copy check received no rendered page, so the gate did not produce findings.

### D-31 — Auth entry screens share the landing palette

**Status:** Accepted direction · **Date:** November 27, 2026

**Decision:** Sign-in, sign-up and password recovery use the landing page's warm greige ground, raised off-white surface, dark text, green primary action, General Sans display face and Switzer interface face. The styles are scoped under `.lp-auth`; the dashboard's existing light/dark tokens remain unchanged.

**Options considered:** Retain the original dark-purple auth card; repoint global `--primary`/surface tokens; create a scoped auth treatment using the established marketing identity. The scoped treatment was chosen to match the requested brand continuity without changing the dashboard or bio pages.

**Tradeoffs and consequences:** Auth pages stay in the warm light palette even when the operating system prefers dark mode, matching the landing page. The Google mark retains Google's official colors. Sign-in, sign-up, reset, OAuth callbacks and existing notices/errors continue through the same Better Auth client.

**Affected documents:** FRONTEND_PLAN.md, LANDING_PAGE.md.

**Verification evidence:** `pnpm typecheck` and `pnpm build` pass. Chromium screenshots cover sign-up, sign-in and recovery at 1440×900 and 390×844; the connected browser confirms form labels, visible keyboard focus and working cross-links, with no page errors. A complete screen-reader/a11y audit remains outstanding.

### D-32 — The Google button is always offered; credentials gate the provider, not the UI

**Status:** Accepted direction · **Date:** November 30, 2026

**Decision:** Sign-in and sign-up always render the "Continue with Google" button. `GOOGLE_CLIENT_ID`/`GOOGLE_CLIENT_SECRET` still decide whether Better Auth registers the social provider (unchanged from D-27); while they are absent, a click shows the sentence "Google sign in is not configured on this deployment yet. Use your password." and issues no request. Password recovery never shows the button.

**Options considered:** Keep hiding the button until credentials exist (D-27's original behavior); always render and let Better Auth's raw provider error surface. Hiding made the screen change shape between deployments and gave no hint that Google sign-in is on the way; a raw provider error would leak an implementation detail to the creator.

**Tradeoffs and consequences:** A deployment without credentials shows a button that cannot complete until the env vars are added — accepted because the credentials are being added next, and the honest inline message follows the product's "admit limits" voice. Server-side provider registration, PKCE, account linking and the API's verifier role are untouched.

**Affected documents:** FRONTEND_PLAN.md §3, SECURITY.md (unchanged — registration stays credential-gated), API_SPEC.md §2 (unchanged).

**Verification evidence:** `pnpm typecheck` and `pnpm build` pass. In the browser, `/login` and `/signup` render the button and `/forgot-password` does not; clicking the button with no credentials renders the sentence above inside the existing `role="alert"` region with no console errors. **Review trigger:** adding the real credentials (then the click must redirect to `accounts.google.com`), or a second social provider.

### D-33 — Dashboard overview is contract-led and primitive-based

**Status:** Accepted direction · **Date:** November 30, 2026

**Decision:** The first dashboard slice uses only currently implemented resource
API responses: account, links, per-link click totals and optional bio profile.
The screen composes shadcn source components and does not invent analytics
overview, campaign, edit or deletion controls whose backend endpoints are not
implemented.

**Tradeoffs:** The first screen is useful but intentionally narrower than the
reference dashboard. Analytics breakdowns, bio editing and link lifecycle
actions remain explicit follow-up work rather than fake UI.

**Affected documents:** `DASHBOARD_IMPLEMENTATION.md`, `FRONTEND_PLAN.md`.

**Verification evidence:** `pnpm typecheck`, `pnpm build`, and REA browser
capture `ev_ea5e81cb2a453f0b889cea209013055c6981e08a723bc2e6e9cfbcde0efddfc5`.
The capture confirmed `/dashboard` preserves the auth gate and redirects to
`/login` when no session is present. Authenticated visual interaction remains
blocked in this environment because no test session was available.

### D-34 — Better Auth uses the configured Supabase Postgres project

**Status:** Accepted · **Date:** November 30, 2026

**Decision:** The web app's `AUTH_DATABASE_URL` points to the configured
Supabase Postgres connection, with `sslmode=require`. Better Auth owns only its
`auth_*` tables; the FastAPI resource tables remain separate by table namespace
and continue to use the root `DATABASE_URL`. The old local
`127.0.0.1:5433/linkpulse_auth` fallback is removed so a missing auth database
configuration fails clearly instead of silently using the test database.

**Reasoning:** The deployment already uses Supabase as its durable database and
must not depend on a local test container for real authentication. Sharing the
Postgres project is acceptable because Better Auth and the resource API have
distinct table ownership and migration paths.

**Operational consequence:** Run Better Auth's migration command with
`web/.env.local` loaded before using sign-up or sign-in:
`cd web && pnpm auth:migrate`. Never point that variable at
`127.0.0.1:5433/linkpulse_test` or run resource Alembic migrations through the
auth connection.

**Verification evidence:** `web/.env.local` now resolves `AUTH_DATABASE_URL`
to the Supabase host/database with SSL required, and `auth.ts` has no local
database fallback. `pnpm typecheck` and `pnpm build` remain required after the
remote auth migration.

### D-35 — Dashboard follows the black-and-green product theme

**Status:** Superseded by D-37 · **Date:** November 30, 2026

**Decision:** The authenticated dashboard is a dark-first black-and-green
surface: near-black canvas, green-tinted cards and borders, lime primary
actions, and green performance bars. The light mode remains green-led with
soft botanical neutrals. Tokens and polish are scoped under `.lp-dashboard` so
the landing and auth surfaces are not recolored accidentally.

**Verification evidence:** `pnpm typecheck` and `pnpm build` pass. The
dashboard shell continues to use the Magic UI animated theme toggler and
shadcn primitives; authenticated screenshot verification remains pending until
a test session is available.

### D-36 — Orange is the LinkPulse secondary brand color

**Status:** Superseded by D-37 · **Date:** December 2, 2026

**Decision:** Replace LinkPulse's brand-green accents with `#F07814` across
the marketing, authentication and dashboard surfaces, including existing
lime highlights, primary actions and decorative signals. Keep green for
semantic success and status feedback, and retain creator-selected bio-page
theme colors. Each surface keeps its own scoped palette and dark/light
adaptations.

**Reasoning:** A single shared orange secondary color gives the product a
consistent brand accent without changing the user-configurable bio themes or
mislabeling success states.

**Affected documents:** `DESIGN_PLAN.md`, `LANDING_PAGE.md`,
`DASHBOARD_IMPLEMENTATION.md`, `FRONTEND_PLAN.md`.

### D-37 — LinkPulse adopts a warm paper and coral design system

**Status:** Accepted direction · **Date:** December 2, 2026

**Decision:** Use Slite's warm editorial visual language as a reference, not
its content or assets. LinkPulse uses a `#FCF8F2` paper ground, `#FFFDF9`
raised surfaces, `#2C2F34` ink and `#F67748` coral brand accent across the
marketing page, auth screens and dashboard. Keep semantic success colors and
creator-selected bio-page themes distinct. Use Garnett as the preferred
typeface with the already licensed local General Sans fallback until Shahil
provides a licensed Garnett webfont.

**Interaction direction:** restrained, accessible dropdown navigation; pill
actions; real destination-app marks; concise product UI previews; subtle
hover/press feedback; no invented customer proof, pricing or analytics.

**Reasoning:** the user's Slite reference combines a warm canvas, charcoal
typography, coral actions, large display type and product UI previews. These
roles fit LinkPulse's creator-oriented link and bio-page product while keeping
its copy, app identity and product claims original and evidence-bounded.

**Affected documents:** `DESIGN_PLAN.md`, `LANDING_PAGE.md`,
`DASHBOARD_IMPLEMENTATION.md`, `FRONTEND_PLAN.md`.


### D-38 — Account-wide analytics scope and overview windows

**Status:** Implemented; live PostgreSQL report SQL smoke passed; guarded integration gate pending · **Date:** December 5, 2026

**Decision:** The all-smart-links report is at `GET /api/v1/analytics/links`.
It includes current active and disabled links of the verified owner, but not
deleted or ownerless links. Current inventory matches the default link list.
The overview's inventory is current; the click and bio page-view cards,
top three links and routing estimate use the last 30 local calendar days,
while the sparkline uses the final seven days. Rankings include only
positive-click links, break count ties by ID, and are capped at 20/3.
Bio views include retained page_view history if a profile is now draft.
Neither deleted-link history nor bio block click counts are mixed into
workspace click totals. Per-link lookup semantics remain unchanged.

**Reasoning:** Consistent scope and date windows make the React dashboard
cards explainable while preventing cross-owner, legacy or soft-deleted
rows from leaking into totals. Aggregations and ranking metadata use one
statement snapshot. No additional event collection or migration is needed.

**Open:** Confirm the guarded PostgreSQL integration cases; API-wide error
envelope normalization, report rate limits, retention enforcement and UI
integration remain pending. No load verification was performed.


### D-39 — Campaign report scopes and bounded member table

**Status:** Implemented; live PostgreSQL report SQL smoke passed; guarded integration gate pending · **Date:** December 5, 2026

**Decision:** In addition to the selected campaign report
(`GET /api/v1/campaigns/{id}/report`), expose `GET /api/v1/campaigns/report`
for the React All campaigns selection. Follow FR-07 current membership,
not the recorded event snapshot (D-06). Both the current campaign and link
must belong to the caller; active/disabled members retain history, while
ungrouped and deleted links are excluded. Return complete filtered totals
and top 20 rankings plus an ID-keyset member page (after_id, limit 1–100,
next_after_id), including zero-click links. The explicit ID key is local
to this report. A single SQL statement supplies report metadata and counts.

**Reasoning:** The dashboard has both campaign scopes; it must not silently
include ungrouped traffic. A bounded complete member table supports later
CSV work without returning an unlimited JSON response. Separate page
requests are not historical snapshots and can reflect intervening changes.

**Open:** Guarded PostgreSQL verification for AN-02b/c, CSV filter parity
(AN-03), report rate limit, global error envelope and live UI integration.
No migration or load evidence needed for the code change, but integration
and capacity evidence remain required for the launch gate.


### D-40 — Bio analytics event and block attribution

**Status:** Implemented; live PostgreSQL report SQL smoke passed; guarded integration pending · **Date:** December 5, 2026

**Decision:** `GET /api/v1/bio/analytics` returns the authenticated creator's
own page, including retained draft history; an unclaimed page returns 200
with null profile metadata and zero-filled counts. View-based breakdowns use
page views only, while block-click events remain a separate stream. Rates
are recorded clicks/views, can exceed 100%, and are null without views.
Use current block metadata for at most 50 blocks (including hidden and
zero-click), top 20 positive-click rows. Preserve historical deleted/missing
and inconsistent foreign-block clicks as unattributed without exposing
foreign metadata. Both bot types are separately counted. No browser
breakdown exists because bio events have no such column.

**Reasoning:** Match the dashboard's bio view and click axes without
inventing unique visitor measures, hiding deleted-block history, or claiming
that every block was displayed to every viewer.

**Open:** Guarded HTTP/auth integration verification, CSV export (AN-03),
retention and client integration.
