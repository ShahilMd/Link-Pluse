# LinkPulse — Security and Privacy Plan

**Version:** 1.0 · **Updated:** November 1, 2026 · **Owner:** Shahil

**Status:** Public-launch requirements and operating procedures. Source-level baseline only; this document is not a completed security audit, penetration test, legal assessment, or compliance certification. Controls marked planned must be implemented and verified before being treated as protection.

Related documents: [PRD](PRD.md), [Architecture](ARCHITECTURE.md), [Testing](TESTING.md), [Roadmap](ROADMAP.md), [Decisions](DECISIONS.md).

## 1. Security objective and scope

Protect creator accounts, private campaign reports, visitor privacy, and the availability and reputation of the short-link service. Public signup increases the potential for automated registration, phishing links, enumeration, account takeover, and resource exhaustion. Email verification establishes control of an email address; it does not establish that a destination is safe or that a creator may access another account.

Launch scope includes the FastAPI API, PostgreSQL, Next.js dashboard, email verification/recovery, hosting/proxy configuration, dependencies, backups, support actions, and abuse handling. Future caches, queues, third-party analytics, billing, and custom domains require a new review when introduced.

## 2. Baseline: what exists and what does not

| Observation from reviewed source | Consequence before public launch |
| --- | --- |
| Link creation now requires a verified token and records an owner | Creation limits and suspension handling are still open |
| Analytics is owner scoped | Two-account tests prove the isolation; IDs are still not access control |
| Redirect writes raw referrer and user-agent before returning 302 | Minimize metadata; test event-write failure isolation and loss reporting |
| Public bio page beacons are sent cross-origin from the web app to the API under `BIO_EVENT_ORIGINS` | Keep the allowlist explicit and scoped to `POST` + `Content-Type`; move the per-process limiter to a shared store before multiple replicas |
| Unique short-code index exists; collision retry is absent | Keep DB uniqueness and add bounded transaction-safe collision handling |
| SQLAlchemy and encrypted database connection settings exist | Verify actual deployment credentials, TLS, access rights, and recovery separately |
| `/health/db` directly uses the application engine | Isolate test paths and return controlled readiness errors without internals |
| Authentication is implemented through the auth server; rate limits, retention and deletion are still to be built | Treat the remaining controls below as planned, not inherited capabilities |

No production data, secrets, or runtime environments were inspected for this document. The baseline does not establish whether any deployed endpoint is exposed.

## 3. Assets and trust boundaries

| Asset / boundary | Protection needed |
| --- | --- |
| Login credentials, session and recovery tokens | Confidentiality, expiry, revocation, safe storage and delivery |
| Creator links, campaigns, reports, email addresses | Owner isolation, minimal collection, authenticated changes and deletion |
| Short codes and destinations | Integrity, uniqueness, no unintended reassignment, suspension enforcement |
| Visitor event timestamps and source metadata | Minimized storage, bounded retention, aggregate-only creator reporting |
| Database credentials, email credentials, deployment access | Secret storage, least privilege, controlled operator access |
| Backups and deletion records | Restricted access, recoverability, expiry and deletion replay |
| Public visitor → redirect API | Untrusted code/header input; anonymous traffic and abuse pressure |
| Creator browser → management/report API | Authentication, authorization, CSRF/session design and input bounds |
| Operator → support/hosting/database | Verified actions, restricted privileges, redacted action records |
| Application → email provider | Bounded sends, token confidentiality, failure/quota handling |

## 4. Threat scenarios and required controls

These are design-review scenarios, not claims that vulnerabilities have been independently validated.

| ID | Scenario | Required control and verification | PRD reference |
| --- | --- | --- | --- |
| SEC-01 | Creator guesses another account's link/campaign/report ID | Scope every query and mutation to authenticated owner; reject cross-owner relationships; test all management/report paths with two accounts | FR-02, FR-07, FR-10 |
| SEC-02 | Attacker reuses verification/recovery token or steals a session | Expiring, single-use verification/recovery tokens; secure representation; reviewed credential/session design; revocation and recovery tests | FR-01, NFR-02 |
| SEC-03 | Automated signups exhaust email or link capacity | Signup/resend/recovery limits, verified email before public link creation, finite account caps, provider quotas, operator signup pause | FR-01, FR-12, FR-17 |
| SEC-04 | Public short link redirects to phishing/malware | Destination policy, public abuse contact, rapid manual suspension, repeat-abuser account control; communicate that syntax validation cannot prove safety | FR-12 |
| SEC-05 | Submitted URL triggers internal network access | Do not fetch destinations on the server in MVP; reject disallowed schemes/credentials/private-network literals/self-loops; re-review SSRF before adding previews or scanners | FR-03, FR-12 |
| SEC-06 | Report/export traffic starves redirects | Bounded dates/pagination/export size/timeouts, rate limits, query-plan review, shared limits across replicas, overload tests and redirect-priority controls | FR-17, NFR-06–07 |
| SEC-07 | Referrer paths/queries or user agents expose visitor information | Persist sanitized referrer hostname only; no raw user-agent/IP/fingerprints by default; test sanitization and logs | NFR-01 |
| SEC-08 | CSV or dashboard content executes attacker-controlled input | Escape displayed content, protect CSV formula-leading values, avoid unsafe HTML rendering, test hostile titles/URLs/feedback | FR-10–11, NFR-02 |
| SEC-09 | Concurrent alias claims or deleted-code reuse misdirect traffic | DB uniqueness, bounded retries, conflict response, reserved aliases, non-personal tombstones; race/deletion tests | FR-04–06 |
| SEC-10 | Proxy/Host input changes returned short-link origin | Trusted configured public origin, explicitly trusted proxy headers/hosts, HTTPS checks; test hostile host/header values | FR-03, NFR-02 |
| SEC-11 | Secrets or customer data leak through logs/errors/support | Redaction, controlled error responses, restricted log access, no secret-bearing URLs, safe feedback intake; review failure responses | FR-13–16 |
| SEC-12 | Backup restoration resurrects deleted accounts or old access | Restore in isolation, replay deletion records, revoke stale access as needed, verify before reconnecting users | NFR-01, NFR-03 |

## 5. Authentication and authorization design review

**Choice recorded: D-22 in [DECISIONS.md](DECISIONS.md), implemented in phase P2.**

Better Auth, running inside the web application, owns passwords, verification, recovery, session storage, expiry and revocation. The FastAPI service is a resource API: it never sees a credential. It verifies the bearer token the web application forwards, using the public keys the auth server publishes on its JWKS endpoint.

| Concern | Where it is handled | Evidence |
| --- | --- | --- |
| Password hashing | The auth server, scrypt by default | Library default, never a plaintext or reversible value in this project |
| Verification and recovery tokens | The auth server, single use, expiring | The API never stores or logs a token |
| Duplicate registration | The auth server answers the same way for an existing address, so an address cannot be probed | `emailAndPassword.requireEmailVerification` with `autoSignIn` off |
| Social sign in | Google through Better Auth's provider, authorization code flow with PKCE (S256) and `prompt=select_account`; the callback URI is `${BETTER_AUTH_URL}/api/auth/callback/google` | `web/src/lib/auth.ts`; a live authorization URL was inspected during BIO-adjacent auth work |
| Social account linking | A Google identity attaches to an existing password account only when that account already verified its email; otherwise the sign in is refused with `account_not_linked` | `accountLinking.requireLocalEmailVerified` set explicitly, not left to a default |
| Social identity provider credentials | Client id and secret are environment values; no Google token is forwarded to FastAPI, which only ever sees the 15 minute JWT | `GOOGLE_CLIENT_ID`/`GOOGLE_CLIENT_SECRET` in `web/.env.example`; the provider is absent when either is missing |
| Session cookie | The web application origin, `Secure`, `HttpOnly`, `SameSite`, `__Host-` prefix in production | The API never receives the session cookie |
| API authentication | A 15 minute bearer token, verified against the cached key set | `app/auth/tokens.py`, fail closed when the auth settings are missing |
| Outage behaviour | A key set outage blocks new sign ins, not request handling; a cached key set keeps redirects working | The key set is cached for an hour and refreshed on an unknown key id |
| Owner checks | Every list, read, write and report endpoint filters by the owner | A second creator receives a non-disclosing 404 |
| Existing anonymous links | They keep a null owner and are never listed for any account | No automatic assignment to an arbitrary account |

Still open before public launch:

- The email provider. The development transport writes the messages to a local outbox; a real provider must be chosen and its delivery, retry and failure states tested.
- Session revocation and suspension must be verified consistent across at least two application instances. The rate limiter is currently per process and must move to a shared store before the service runs on more than one replica.
- Owner checks must be extended to campaigns, pages, exports and every future endpoint, not only the link routes.

## 6. URL safety, abuse, and resource controls

A URL shortener intentionally redirects visitors. Preserve this intended behavior while preventing unbounded creation and obvious invalid destinations.

Before launch, document the exact validation policy, including HTTP(S), size limits, embedded credentials, private-network literals, self-loop destinations, custom alias characters/length, and reserved routes. Do not add preview fetching, URL unshortening, remote screenshots or server-side scanning without a separate network-access review.

Publish finite account link caps and request/report/export bounds. Values remain open until measured; do not promise unlimited use. Rate-limit signup, verification resends, login/recovery, create/update and costly reports using backing that works across replicas. Keep failed-auth limits from becoming an easy denial-of-service against a known account.

Abuse workflow:

1. Receive report through the published abuse contact; acknowledge without exposing creator identity or private reports.
2. Record reported short code, observed issue, time, and minimal evidence in a restricted record. Do not visit suspect destinations from privileged environments.
3. Assess urgency; suspend a harmful link/account when justified, preserving a minimal action record.
4. Confirm suspension takes effect across instances and any future caches. Do not reassign the code.
5. Review repeat abuse and adjust controls; communicate appropriately without publishing sensitive evidence.

## 7. Privacy and data lifecycle

The following are **proposed policy targets** from the PRD. Shahil must finalize them, verify implementation, and review applicable obligations before public launch. This document does not state current legal requirements.

| Data | Purpose / storage policy | Proposed lifecycle |
| --- | --- | --- |
| Creator email/auth reference | Account access and recovery; restrict access | Active account plus finalized deletion process |
| Link destination/title/campaign | Creator service; destinations may contain sensitive query values | Owner-controlled; remove during verified deletion according to final policy |
| Click timestamp and link association | Recorded-request analytics | 90 days |
| Referrer hostname | Aggregate source breakdown; unknown when absent/invalid | Same 90-day event window; strip path/query/credentials before persistence |
| Raw IP, raw user-agent, fingerprints, visitor analytics cookies | No MVP need established | Do not persist by default |
| Redacted operational logs | Troubleshooting and abuse/security operation | 14 days |
| Rolling backups | Recovery | 30 days; restricted, encrypted where supported/verified |
| Non-personal short-code tombstone | Prevent code reassignment | Retain code without destination or creator identity; review growth impact |
| Feedback/support records | Resolve requests and guide improvements | Define a purpose-based retention period before collecting; redact secrets/visitor data |

Creator reports expose aggregates, not raw visitor headers or identifiers. Do not treat “unknown referrer” as evidence of a direct human visit. Destination/query values and account emails must not be casually copied to logs, analytics tools, or public issues.

Verified account deletion target: remove live personal, link and event data within 7 days; backups expire within 30 days. Authenticate the request or verify ownership through a documented secure support procedure. Keep a minimal deletion record sufficient to replay removal after restore; finalize its content and retention without retaining unnecessary identity. Explain backup expiry and reporting loss to the creator. Test account deletion using synthetic accounts and verify another owner's data survives.

Publish a plain privacy notice and terms before public signup. Explain collected data, purpose, retention, analytics limitations, support/deletion routes, and relevant providers. Review applicable India privacy obligations with current authoritative information or qualified advice before claiming compliance.

## 8. Configuration, dependencies, and operator access

- Separate development, isolated test, staging and production credentials/databases. Never run destructive tests against production or a shared development database.
- Keep secrets outside source control. Do not print `.env` values during debugging or document authoring. Rotate a credential if exposure is confirmed; removing it from a file does not revoke it.
- Use least-privilege runtime DB access and separate migration/operator permissions where practical. Restrict hosting, database and email-provider administration; require strong operator account protection.
- Pin or lock dependency resolution; review relevant dependency alerts before launch and when updating. Record accepted low-risk issues with owner and expiry.
- Enforce HTTPS and validate actual DB encryption settings on the chosen provider. Check proxy trust, public origin, CORS and error responses on deployed infrastructure.
- Keep health responses minimal. Readiness must handle DB failure without credentials, stack traces or network details in the response.

## 9. Monitoring and response

Monitor redirect errors/latency, event-write loss, DB pool saturation, storage/quotas, auth/email failures, rate-limit events and abuse reports with redacted data. Alerts must reach a working operator channel; configuring an alert without testing delivery is not evidence.

Use the PRD thresholds: investigate/rollback when redirect errors exceed 1% for 5 minutes or p95 exceeds 500 ms for 10 minutes; act immediately on correctness defects or suspected data exposure regardless of volume. Quota alerts at 70% and 90% support capacity planning. These are proposed operational thresholds, not an external SLA.

Incident checklist, owned by Shahil:

1. Record discovery time and affected path; classify privacy/security, redirect availability, data integrity or abuse.
2. Contain: pause new registrations or expensive management work when needed; suspend affected links/accounts; revoke exposed access. Preserve safe existing redirects where possible.
3. Preserve minimal redacted evidence and deployment/configuration identifiers in a restricted incident record. Do not post secrets or visitor data publicly.
4. Identify scope and cause; restore or roll back safely. If credentials were exposed, rotate them rather than only redeploying.
5. Verify owner isolation, redirect correctness, data integrity and recovery. Replay deletion records after any restore.
6. Assess affected-user communication and applicable reporting obligations using current guidance; publish operational status without speculative facts.
7. Resume only after containment and relevant regression checks; record owner approval, follow-up tasks and a short retrospective.

## 10. Recovery and launch security gate

Proposed recovery objectives: daily backups, RPO ≤24 hours and RTO ≤4 hours. Confirm the chosen hosting plan permits reliable exports/backups and restore into an isolated environment. Measure recovery time, verify row/relationship integrity, apply deletion records, and confirm stale credentials/sessions cannot be unintentionally reactivated. Record evidence and restore limitations.

Before public signup:

- [ ] Auth/session/recovery design and owner migration reviewed.
- [ ] Two-account authorization, token expiry/reuse, verification, suspension and CSV protections tested.
- [ ] Rate limits, signup/email quotas and public account caps measured and enforced across replicas.
- [ ] Privacy minimization, expiry, deletion and restore behavior verified.
- [ ] Support/abuse contacts and incident alerts work; incident and rollback rehearsal completed.
- [ ] HTTPS, trusted origin/proxy, secrets, dependencies and DB access reviewed on intended deployment.
- [ ] No unresolved critical/high-risk issue affects public paths. Lower-risk exceptions have a reason, owner and review date.

Record test/review evidence in [TESTING.md](TESTING.md) and milestone status in [ROADMAP.md](ROADMAP.md). Revisit this plan after auth changes, new data collection/providers, cache/queue introduction, meaningful incidents, and before expanding promotion beyond tested capacity.
