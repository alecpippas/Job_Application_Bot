# DB Schema Stubs

## Purpose

Define the canonical Postgres schema stubs for Milestone 1 so backend, runtime, and API work can proceed without inventing incompatible persistence shapes.

## Status

- Current status: `Approved (Milestone 1 + M2.1 discovery-intent extension + Milestone 5 domain_pacing_state)`
- Primary drafting owner: backend/data agent
- Reconciliation owner: planner/reviewer agent

## Scope

This document is normative for:

- canonical relational tables and ownership
- ID, FK, status, and timestamp conventions
- minimal required columns for each table
- uniqueness and referential constraints required for M1

This document is informative for:

- SQL type selection details
- migration ordering and backfill strategy
- index tuning beyond listed intent

## Related Documents

- [Contract Conventions](../CONVENTIONS.md)
- [API Contracts](../api/API_CONTRACTS.md)
- [Runtime Contracts](../runtime/RUNTIME_CONTRACTS.md)
- [Application State Machine](../runtime/APPLICATION_STATE_MACHINE.md)
- [Event Schemas](../events/EVENT_SCHEMAS.md)

## Conventions Used

- table names are plural `snake_case`
- primary keys are string IDs with stable prefixes
- foreign keys are `<resource>_id`
- timestamps are UTC and suffixed `_at`
- state/status values are lowercase `snake_case`
- soft-delete is not used in M1 unless explicitly documented for a table

## Storage Boundary Rules

- Postgres is the canonical store for structured business entities and run snapshots.
- Qdrant stores derived embeddings only; it does not replace canonical SQL records.
- MongoDB stores append-only event streams and decision logs.
- Artifact storage (filesystem/MinIO) stores binaries, traces, screenshots, raw payloads.
- SQL rows may reference artifacts by `artifact_id` or `artifact_path`, but must not inline large binary content.

## Global Field and Key Rules

### Required shared fields

All lifecycle-managed entities MUST include:

- `id`
- `created_at`
- `updated_at`

All externally sourced entities SHOULD include:

- `source`
- `source_id`

### ID prefix map

- `profiles.id` -> `profile_`
- `job_preferences.id` -> `pref_`
- `portal_accounts_meta.id` -> `portal_meta_`
- `resumes.id` -> `resume_`
- `resume_versions.id` -> `resume_ver_`
- `cover_letters.id` -> `cover_`
- `answer_bank.id` -> `answer_`
- `discovery_runs.id` -> `disc_run_`
- `discovery_targets.id` -> `disc_tgt_`
- `resolved_boards.id` -> `disc_board_`
- `jobs.id` -> `job_`
- `job_sources.id` -> `job_src_`
- `job_rankings.id` -> `rank_`
- `applications.id` -> `app_`
- `application_runs.id` -> `run_`
- `application_steps.id` -> `step_`
- `manual_tasks.id` -> `task_`
- `domain_policies.id` -> `policy_`

## Canonical Table Stubs

### Identity and preferences

#### `profiles`

- Purpose: canonical applicant profile used by API and runtime projections.
- PK: `id`
- Required columns: `full_name`, `email`, `phone`, `location_city`, `location_region`, `location_country`, `linkedin_url`, `portfolio_url`, `work_authorization`, `requires_sponsorship`, `created_at`, `updated_at`
- Status field: none (single active profile in M1)
- Notable uniqueness: `email` unique for local profile record
- Related contracts: profile endpoints in [API Contracts](../api/API_CONTRACTS.md)

#### `job_preferences`

- Purpose: persisted user intent for discovery ranking and filtering.
- PK: `id`
- FKs: `profile_id -> profiles.id`
- Required columns: `preferred_titles_json`, `preferred_locations_json`, `remote_preference`, `employment_types_json`, `salary_min`, `salary_currency`, `exclude_keywords_json`, `include_keywords_json`, `created_at`, `updated_at`
- Status field: none
- Notable uniqueness: one active preferences row per profile (`profile_id` unique)
- Related contracts: discovery query defaults in [API Contracts](../api/API_CONTRACTS.md)

#### `portal_accounts_meta`

- Purpose: non-secret metadata for configured portal credentials.
- PK: `id`
- FKs: `profile_id -> profiles.id`
- Required columns: `portal_key`, `account_label`, `login_identifier_hint`, `last_validated_at`, `session_status`, `session_artifact_ref`, `created_at`, `updated_at`
- Status field: `session_status` (`unknown`, `valid`, `expired`, `invalid`)
- Notable uniqueness: unique (`profile_id`, `portal_key`, `account_label`)
- Related contracts: config docs and runtime `PortalSession`

### Applicant materials

#### `resumes`

- Purpose: logical resume document container.
- PK: `id`
- FKs: `profile_id -> profiles.id`
- Required columns: `name`, `is_default`, `created_at`, `updated_at`
- Status field: `status` (`active`, `archived`)
- Notable uniqueness: one default resume per profile (`profile_id` filtered by `is_default=true`)
- Related contracts: resume APIs

#### `resume_versions`

- Purpose: immutable version history for each resume.
- PK: `id`
- FKs: `resume_id -> resumes.id`
- Required columns: `version_number`, `artifact_id`, `artifact_path`, `file_name`, `mime_type`, `file_size_bytes`, `sha256`, `parsed_text_ref`, `created_at`, `updated_at`
- Status field: none
- Notable uniqueness: unique (`resume_id`, `version_number`)
- Related contracts: run start payload (`resume_version_id`)

#### `cover_letters`

- Purpose: reusable cover letter templates/snippets.
- PK: `id`
- FKs: `profile_id -> profiles.id`
- Required columns: `title`, `body_markdown`, `target_role_hint`, `target_company_hint`, `created_at`, `updated_at`
- Status field: `status` (`active`, `archived`)
- Notable uniqueness: none in M1
- Related contracts: applicant materials APIs

#### `answer_bank`

- Purpose: canonical reusable answers for form/autofill.
- PK: `id`
- FKs: `profile_id -> profiles.id`
- Required columns: `question_key`, `question_text`, `answer_text`, `answer_format`, `source`, `confidence`, `created_at`, `updated_at`
- Status field: `status` (`active`, `archived`)
- Notable uniqueness: unique (`profile_id`, `question_key`)
- Related contracts: answer bank APIs, runtime answer retrieval

### Job discovery

#### `discovery_runs`

- Purpose: persisted progress and result summary for one discovery ingestion/ranking pass.
- PK: `id`
- FKs: `profile_id -> profiles.id`
- Required columns: `status`, `phase`, optional `sub_phase`, `resolution_strategy`, `source_count`, `companies_targeted`, `companies_resolved`, `boards_resolved`, `companies_failed`, `robots_denied_count`, `jobs_seen`, `jobs_created`, `jobs_updated`, `error_code`, `started_at`, `finished_at`, `created_at`, `updated_at`
- Optional columns: `intent_snapshot_json` (JSON document of the accepted [discovery intent](../../architecture/DISCOVERY_INTENT_AND_RESOLUTION.md)); legacy rows may omit until backfilled.
- Status field: `status` (`queued`, `running`, `completed`, `failed`, `cancelled`)
- Notable uniqueness: none
- Related contracts: discovery run APIs and discovery pipeline reporting; `POST /api/discovery-runs` in [API Contracts](../api/API_CONTRACTS.md)
- Notes: `source_count` remains for backward compatibility (e.g. distinct connectors or boards touched); `boards_resolved` is the preferred progress counter for intent-driven runs.

#### `discovery_targets`

- Purpose: optional per-employer rows for a discovery run (supports progress UI and manual resolution tasks when automatic careers URL resolution fails).
- PK: `id`
- FKs: `discovery_run_id -> discovery_runs.id`
- Required columns: `company_name`, `status`, `created_at`, `updated_at`
- Optional columns: `domain_guess`, `careers_url_resolved`, `priority`, `error_code`
- Status field: `status` (`pending`, `resolving`, `resolved`, `failed`, `skipped`)
- Notable uniqueness: none (same employer may appear in multiple runs)
- Related contracts: intent-driven discovery; may be omitted if the implementation stores targets only inside `intent_snapshot_json` until expanded.

#### `resolved_boards`

- Purpose: audit trail of ATS boards resolved at **runtime** (e.g. Greenhouse `board_token`, Ashby org slug, Lever base URL) — not copied from static env config.
- PK: `id`
- FKs: `discovery_run_id -> discovery_runs.id`, optional `discovery_target_id -> discovery_targets.id`
- Required columns: `vendor`, `connector_params_json`, `status`, `created_at`, `updated_at`
- Optional columns: `careers_url`, `source_url`, `confidence`, `error_code`
- Status field: `status` (`resolved`, `failed`, `skipped`)
- Notable uniqueness: none (same logical board may be re-resolved across runs; dedupe of `jobs` uses `jobs.fingerprint` / source identity)
- Related contracts: connector parameter shapes are vendor-specific JSON; must not be required in `.env` as the primary configuration model.

#### `job_sources`

- Purpose: normalized external source identity.
- PK: `id`
- Required columns: `source`, `source_org_id`, `source_org_name`, `source_base_url`, `created_at`, `updated_at`
- Status field: none
- Notable uniqueness: unique (`source`, `source_org_id`)
- Related contracts: discovery trigger/list APIs

#### `jobs`

- Purpose: canonical discovered job posting.
- PK: `id`
- FKs: `job_source_id -> job_sources.id`
- Required columns: `canonical_url`, `title`, `company_name`, `location_text`, `is_remote`, `employment_type`, `description_text`, `posted_at`, `discovered_at`, `source`, `source_id`, `raw_payload_artifact_ref`, `fingerprint`, `created_at`, `updated_at`
- Status field: `status` (`discovered`, `queued`, `applied`, `closed`, `ignored`)
- Notable uniqueness: unique (`fingerprint`), unique (`source`, `source_id`) when present
- Related contracts: jobs list/queue APIs

#### `job_rankings`

- Purpose: persisted ranking/scoring output per job and preference context.
- PK: `id`
- FKs: `job_id -> jobs.id`, `profile_id -> profiles.id`
- Required columns: `score_total`, `score_title`, `score_semantic`, `score_location`, `score_recency`, `score_penalty`, `reason_summary`, `ranked_at`, `created_at`, `updated_at`
- Status field: none
- Notable uniqueness: unique (`job_id`, `profile_id`, `ranked_at`)
- Related contracts: discovery results and sorting APIs

### Application execution

#### `applications`

- Purpose: stable record tying a profile to a target job application lifecycle.
- PK: `id`
- FKs: `job_id -> jobs.id`, `profile_id -> profiles.id`, `selected_resume_version_id -> resume_versions.id`
- Required columns: `status`, `queued_at`, `submitted_at`, `last_run_id`, `submission_artifact_ref`, `created_at`, `updated_at`
- Status field: `status` aligns with app-level lifecycle (`queued`, `in_progress`, `paused`, `submitted`, `failed`, `cancelled`)
- Notable uniqueness: unique (`job_id`, `profile_id`)
- Related contracts: run control endpoints and state machine

#### `application_runs`

- Purpose: one execution attempt for an application.
- PK: `id`
- FKs: `application_id -> applications.id`, `job_id -> jobs.id`, `profile_id -> profiles.id`, `resume_version_id -> resume_versions.id`
- Required columns: `status`, `pause_reason`, `failure_code`, `current_step_id`, `profile_snapshot_ref`, `started_at`, `ended_at`, `last_checkpoint_at`, `created_at`, `updated_at`
- Status field: exact top-level state machine values (`queued`, `running`, `paused`, `submitted`, `failed`, `cancelled`)
- Notable uniqueness: none
- Related contracts: runtime `ApplicationRun`, state machine, events

#### `application_steps`

- Purpose: step-level execution log projection for quick querying.
- PK: `id`
- FKs: `run_id -> application_runs.id`
- Required columns: `step_index`, `action_type`, `target_ref`, `outcome`, `error_code`, `artifact_ref`, `occurred_at`, `created_at`, `updated_at`
- Status field: `outcome` (`succeeded`, `failed`, `skipped`, `blocked`)
- Notable uniqueness: unique (`run_id`, `step_index`)
- Related contracts: runtime `ApplicationAction`, event replay API

#### `manual_tasks`

- Purpose: human-in-the-loop task queue for blocked runs.
- PK: `id`
- FKs: `run_id -> application_runs.id`, `application_id -> applications.id`
- Required columns: `task_type`, `reason_code`, `status`, `instructions`, `context_json`, `due_at`, `resolved_at`, `created_at`, `updated_at`
- Status field: `status` (`open`, `in_progress`, `resolved`, `cancelled`)
- Notable uniqueness: none
- Related contracts: pause/recovery flows, operator APIs

#### `domain_policies`

- Purpose: per-domain runtime safeguards and override knobs.
- PK: `id`
- Required columns: `domain`, `is_enabled`, `max_concurrency`, `min_delay_ms`, `cooldown_seconds`, `requires_manual_before_submit`, `policy_json`, `created_at`, `updated_at`
- Status field: none
- Notable uniqueness: unique (`domain`)
- Related contracts: runtime pacing and safety behavior

#### `domain_pacing_state`

- Purpose: per-host outbound pacing cursor (Milestone 5) — last fetch timestamp to enforce `domain_policies.min_delay_ms` and related limits; complements `domain_policies`.
- PK: `domain` (host key string; same namespace as `domain_policies.domain`)
- Required columns: `last_request_at`
- Status field: none
- Notable uniqueness: primary key (`domain`)
- Related contracts: discovery pacing (`RATE_LIMIT_DOMAIN_THROTTLED`), [Error Codes](../errors/ERROR_CODES.md)

## Baseline FK Integrity Rules

- Deleting a `profiles` row is out of scope for M1 and should be blocked once dependent rows exist.
- Deleting `jobs` with linked `applications` is forbidden.
- Deleting `application_runs` with linked `application_steps` is forbidden.
- Deleting a `discovery_runs` row SHOULD cascade or block on `discovery_targets` and `resolved_boards` per implementation policy (local desktop: cascade is acceptable).
- Mutable tables SHOULD update `updated_at` on every write.

## Open Questions

- Should `profile_snapshot_ref` in `application_runs` point to an artifact blob or a JSONB snapshot column?
- Should `job_rankings` retain full historical runs or be compacted to latest-per-job/profile for M2?
- Should `manual_tasks.context_json` be normalized in M2 if query requirements increase?

## Change Log

- Milestone 1 structure seeded by planner/reviewer agent.
- Milestone 1 baseline schema stubs completed with canonical table definitions and constraints.
- Final planner/reviewer reconciliation added `discovery_runs` persistence required for the approved discovery progress API.
- **M2.1:** Extended `discovery_runs` for intent snapshots and multi-stage progress; added `discovery_targets` and `resolved_boards` for employer-level and board-level resolution audit (see [MILESTONE_2_1](../../milestones/MILESTONE_2_1.md)).
- **M5:** Added `domain_pacing_state` for per-host discovery pacing (see [MILESTONE_5](../../milestones/MILESTONE_5.md)).
