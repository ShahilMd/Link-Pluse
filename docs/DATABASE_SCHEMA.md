# LinkPulse — Database Schema v2 (PostgreSQL)

**Version:** 1.0 · **Date:** November 22, 2026 · **Status:** Design for migration planning. Every change lands via Alembic with reviewed existing-data transitions (ARCHITECTURE.md §5).

Entity relationship summary:

```mermaid
erDiagram
    users ||--o{ sessions : has
    users ||--o{ auth_tokens : has
    users ||--o{ short_links : owns
    users ||--o{ campaigns : owns
    users ||--|| bio_profiles : has_one
    campaigns ||--o{ short_links : groups
    short_links ||--o{ click_events : records
    bio_profiles ||--o{ bio_blocks : contains
    bio_profiles ||--o{ bio_page_events : records
    bio_blocks ||--o{ bio_page_events : clicked_in
    short_links ||--o| bio_blocks : referenced_by
    code_tombstones }|--|| short_links : retires
```

## 1. Tables

### `users`

| Column | Type | Constraints / notes |
| --- | --- | --- |
| `id` | uuid | PK, `gen_random_uuid()` (pgcrypto) |
| `email` | citext | UNIQUE NOT NULL |
| `password_hash` | text | NOT NULL (argon2id or bcrypt — decided in auth design, DECISIONS.md) |
| `display_name` | varchar(60) | NULL |
| `status` | varchar(16) | NOT NULL default `'active'` — `active / suspended / deleted` |
| `email_verified_at` | timestamptz | NULL = unverified; unverified cannot create public links (FR-01) |
| `plan` | varchar(16) | NOT NULL default `'free'` — `free / creator / pro` (billing post-launch; manual flips) |
| `created_at` / `updated_at` | timestamptz | NOT NULL, server defaults |

### `sessions`

| Column | Type | Constraints / notes |
| --- | --- | --- |
| `id` | uuid | PK |
| `user_id` | uuid | FK → users ON DELETE CASCADE, INDEX |
| `token_hash` | text | UNIQUE NOT NULL — only the hash is stored |
| `created_at` / `expires_at` / `revoked_at` | timestamptz | sliding expiry per auth design |

### `auth_tokens` (email verification + password reset)

| Column | Type | Constraints / notes |
| --- | --- | --- |
| `id` | uuid | PK |
| `user_id` | uuid | FK → users ON DELETE CASCADE, INDEX |
| `kind` | varchar(24) | `verify_email / password_reset` |
| `token_hash` | text | UNIQUE NOT NULL |
| `expires_at` / `consumed_at` / `created_at` | timestamptz | single-use: consume on success |

### `campaigns`

| Column | Type | Constraints / notes |
| --- | --- | --- |
| `id` | integer | PK (serial) |
| `owner_id` | uuid | FK → users, INDEX |
| `name` | varchar(80) | NOT NULL; UNIQUE(owner_id, name) |
| `created_at` | timestamptz | server default |

### `short_links` (extends existing)

| Column | Type | Constraints / notes |
| --- | --- | --- |
| `id` | integer | PK (serial) (existing) |
| `owner_id` | uuid | FK → users ON DELETE CASCADE, NULL allowed only for pre-account links, INDEX (anonymous-link migration policy per DECISIONS.md) |
| `campaign_id` | integer | FK → campaigns ON DELETE SET NULL, NULL = ungrouped |
| `title` | varchar(120) | NULL |
| `original_url` | text | NOT NULL (existing) |
| `short_code` | varchar(12) | **UNIQUE NOT NULL, case-sensitive** (existing). Alias + generated share one namespace |
| `status` | varchar(16) | NOT NULL default `'active'`, CHECK `active / disabled / deleted` |
| `deep_link_enabled` | boolean | NOT NULL default `true` |
| `og_title` / `og_description` | varchar(200/300) | NULL |
| `og_image` | text | NULL |
| `created_at` / `updated_at` / `deleted_at` | timestamptz | `updated_at` has `now()` on update; `deleted_at` for soft delete before cascade purge |

### `click_events` (extends existing)

| Column | Type | Constraints / notes |
| --- | --- | --- |
| `id` | integer | PK (serial) (existing) |
| `short_link_id` | integer | FK → short_links ON DELETE CASCADE, INDEX (existing) |
| `clicked_at` | timestamptz | NOT NULL server default (existing) |
| `referrer_host` | varchar(253) | NULL — sanitized hostname only (replaces raw `referrer`) |
| `device_type` / `os` / `browser` | varchar(24) | NULL (new, parsed) |
| `source_app` | varchar(24) | NULL (new) |
| `country` | char(2) | NULL (new) |
| `is_bot` | boolean | NOT NULL default `false` |
| `deep_link_action` | varchar(24) | NOT NULL default `'none'` |
| `campaign_id` | integer | NULL — denormalized snapshot at click time, **no foreign key**: deleting a campaign must not erase recorded history. Recorded for the deferred historical-attribution review (D-06); MVP campaign reports group by **current membership** (FR-07). INDEX `(campaign_id, clicked_at)` |

**Migration note:** existing `referrer` / `user_agent` raw columns are dropped after a sanitize-and-copy step; PRD NFR-01 requires this change. INDEX `(short_link_id, clicked_at)`, plus a plain `(clicked_at)` index for the retention job.

### `bio_profiles`

| Column | Type | Constraints / notes |
| --- | --- | --- |
| `id` | bigint | PK identity |
| `owner_id` | uuid | FK → users ON DELETE CASCADE, UNIQUE (one page per account in v2) |
| `username` | citext | UNIQUE NOT NULL — pattern `^[a-z0-9_.]{3,30}$` + reserved list checked in app |
| `display_name` / `bio` | varchar(60/160) | NULL |
| `avatar_url` | text | NULL |
| `social_icons` | jsonb | NOT NULL default `'[]'` — max 8 items, validated shape |
| `theme` | jsonb | NOT NULL default preset `midnight` — validated against theme schema |
| `seo_title` / `seo_description` | varchar(70/160) | NULL |
| `status` | varchar(16) | NOT NULL default `'draft'` — `draft / published` |
| `created_at` / `updated_at` | timestamptz | |

### `bio_blocks`

| Column | Type | Constraints / notes |
| --- | --- | --- |
| `id` | bigint | PK identity |
| `profile_id` | bigint | FK → bio_profiles ON DELETE CASCADE, INDEX |
| `type` | varchar(24) | NOT NULL — enum per BIO_PAGES.md §2.2 |
| `sort_order` | integer | NOT NULL — dense ordering maintained by reorder endpoint |
| `title` | varchar(120) | NULL |
| `url` | text | NULL — validated per FR-12 policy |
| `short_link_id` | bigint | FK → short_links ON DELETE SET NULL, NULL — for `smart_link_ref` blocks |
| `payload` | jsonb | NOT NULL default `'{}'` |
| `is_visible` | boolean | NOT NULL default `true` |
| `created_at` / `updated_at` | timestamptz | |

CHECK: `url` and `short_link_id` are never both set (the per-type "exactly one" rule is enforced by the API); `sort_order >= 0`. Composite INDEX `(profile_id, sort_order)`. Partial UNIQUE index on `profile_id` where `type = 'social_icons'` (the social row is placeable once). A `BEFORE UPDATE OF short_link_id` trigger hides a `smart_link_ref` block when its reference becomes NULL, so a page never renders a dead button when a smart link is deleted.

### `bio_page_events`

| Column | Type | Constraints / notes |
| --- | --- | --- |
| `id` | bigint | PK identity |
| `bio_profile_id` | bigint | FK ON DELETE CASCADE, INDEX `(bio_profile_id, occurred_at)` |
| `block_id` | bigint | FK → bio_blocks ON DELETE SET NULL, NULL |
| `event_type` | varchar(16) | `page_view / block_click` |
| `occurred_at` | timestamptz | NOT NULL server default |
| `referrer_host`, `device_type`, `os`, `source_app` | varchar | NULL, parsed |
| `country` | char(2) | NULL |
| `is_bot` | boolean | default `false` |

### `code_tombstones`

| Column | Type | Constraints / notes |
| --- | --- | --- |
| `code` | varchar(12) | PK — never reassigned |
| `retired_at` | timestamptz | NOT NULL |

### `deep_link_rules` (phase 2 of the engine — v1 ships from versioned JSON in repo)

Same shape as the adapter registry in DEEP_LINKING_ENGINE.md §3. Add when an admin UI or hot-update need is measured; not required for launch.

## 2. Global invariants

1. **Owner scoping:** every query on links, campaigns, bio profiles, blocks, events filters by `owner_id` (directly or via join). A valid ID is never authorization (ARCHITECTURE §5).
2. **Race safety:** username/alias/code uniqueness is enforced by DB unique constraints; application pre-checks are UX-only. Concurrent claims → exactly one winner, loser gets 409.
3. **Soft-then-hard delete:** `status='deleted'` + `deleted_at` hides immediately; a retention job hard-deletes cascades after 30 days and writes a tombstone. Account deletion follows NFR-01 (7-day live-data removal).
4. **Case rules:** `short_code` is case-sensitive (existing contract); `username`/`email` are citext (case-insensitive uniqueness, lowercase display).
5. **Retention job targets:** `click_events`, `bio_page_events` older than 90 days deleted in bounded batches (≤10k rows/run), idempotent, observable.

## 3. Migration sequence (Alembic, one revision per step)

| Rev | Change | Existing-data handling |
| --- | --- | --- |
| `20261025_01_initial_schema` | short_links, click_events (raw referrer/user_agent) | — |
| `20261123_02_click_events_privacy` | parsed analytics columns; drop raw referrer/user_agent | Copy hostname via SQL `regexp` best-effort, else NULL; drop raw cols |
| `20261123_03_link_deep_link_fields` | short_links: deep_link_enabled, og_* | — |
| `20261123_04_accounts_and_ownership` | users table; short_links.owner_id | Anonymous links keep a null owner, never listed or granted |
| `20261123_05_bio_pages` | bio_profiles, bio_blocks, bio_page_events; citext | — |
| `20261204_06_campaigns_and_link_lifecycle` | campaigns; short_links campaign/title/status/updated/deleted; click_events.campaign_id; retention indexes | Existing links default to `status='active'` and stay ungrouped |
| `07_tombstones` (planned) | code_tombstones, written by the 30-day link purge job | — |

Each revision: tested upgrade on a fresh isolated DB + downgrade rehearsal (M1 gate G1).

**Applied so far:** `01`–`06`. Revision `20261204_06` was rehearsed `upgrade head` → `downgrade 20261123_05` → `upgrade head` on the guarded test database (`127.0.0.1:5433/linkpulse_test`), and the full suite runs against the migrated schema.

