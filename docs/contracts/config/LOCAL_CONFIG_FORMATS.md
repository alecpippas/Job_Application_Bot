# Local Config Formats

## Purpose

Define the local-only configuration files used for credentials, applicant profile data, and runtime settings in the single-user desktop deployment model.

## Status

- Current status: `Approved (Milestone 1 + M2.1 discovery-scope clarification)`
- Primary drafting owner: backend/data agent
- Review partners: browser automation builder agent and infra/QA agent
- Reconciliation owner: planner/reviewer agent

## Scope

This document is normative for:

- local config file names and required sections
- key-level shape requirements for M1
- secret-handling boundaries and validation requirements

This document is informative for:

- OS-specific file permission commands
- future schema evolution/migration strategy

## Related Documents

- [Contract Conventions](../CONVENTIONS.md)
- [API Contracts](../api/API_CONTRACTS.md)
- [Runtime Contracts](../runtime/RUNTIME_CONTRACTS.md)
- [Error Codes](../errors/ERROR_CODES.md)

## Conventions Used

- config files use TOML
- keys use `snake_case`
- local-only files use the `.local.toml` suffix
- checked-in templates use the `.example.toml` suffix

## File Rules

- local config files are ignored by git
- `.example.toml` files are checked in
- no secrets are stored in docs or committed files
- runtime code should fail clearly when required local files are missing
- all config files SHOULD include a `schema_version` integer

## Canonical File Set (M1)

- `config/portal_accounts.local.toml` (required for runtime login automation)
- `config/profile.local.toml` (required bootstrap profile values)
- `config/runtime.local.toml` (required runtime tuning and model settings)
- `config/*.example.toml` mirrors for onboarding (no secrets)

## Validation Failure Behavior

- Missing required file: raise `CONFIG_FILE_MISSING`.
- TOML parse failure: raise `CONFIG_PARSE_ERROR`.
- Missing required key: raise `CONFIG_REQUIRED_KEY_MISSING`.
- Unsupported enum value: raise `CONFIG_INVALID_VALUE`.
- Secret accidentally placed in an example file: CI/lint should fail with `CONFIG_SECRET_IN_TEMPLATE`.

## Required Config Files

### `config/portal_accounts.local.toml`

#### Purpose

Provide login credentials and account-level portal overrides. This is the only config file intended to contain passwords.

#### Required top-level keys

- `schema_version` (int)
- `defaults` (table)
- `portals` (table of subtables)

#### `defaults` required keys

- `username` (string, may be blank if email is used)
- `email` (string, may be blank if username is used)
- `password` (string, secret)

#### `defaults` optional keys

- `mfa_mode` (`none` | `totp` | `manual`)
- `totp_secret` (string, secret; only when `mfa_mode = "totp"`)
- `account_label` (string)

#### `portals.<portal_key>` required keys

- `enabled` (bool)

#### `portals.<portal_key>` optional keys

- `username`, `email`, `password` (override defaults)
- `mfa_mode`, `totp_secret`
- `login_url` (string URL)
- `account_label` (string)
- `notes` (string)

#### Portal key rules

- `<portal_key>` MUST be lowercase `snake_case` and stable (e.g. `greenhouse`, `lever`, `workday`).
- Unknown portal keys are allowed but ignored unless runtime has a matching connector.

#### Discovery vs application credentials (normative, M2.1)

- **`portal_accounts.local.toml` is for apply-time login automation**, not for configuring which job boards to crawl or for storing per-employer ATS board identifiers (Greenhouse board tokens, Ashby org slugs, etc.).
- **Discovery “what to find”** is expressed via the **discovery intent** API (`POST /api/discovery-runs`) and persisted snapshots on `discovery_runs` / related tables per [DB Schema Stubs](../db/DB_SCHEMA_STUBS.md), not as a primary model of `JOB_BOT_DISCOVERY_*` scalars in `.env`.
- **Integration secrets** (web search API keys, optional LLM keys) MAY remain in environment variables or in a future `runtime.local.toml` section as **non-per-employer** secrets; they MUST NOT be confused with per-board connector parameters. See [Discovery intent and resolution](../../architecture/DISCOVERY_INTENT_AND_RESOLUTION.md).

### `config/profile.local.toml`

#### Purpose

Provide bootstrap profile values before profile APIs/UI are populated. API-backed profile data becomes canonical after first sync.

#### Required top-level keys

- `schema_version` (int)
- `identity` (table)
- `contact` (table)
- `eligibility` (table)

#### `identity` required keys

- `first_name` (string)
- `last_name` (string)

#### `identity` optional keys

- `preferred_name` (string)
- `pronouns` (string)
- `headline` (string)

#### `contact` required keys

- `email` (string)
- `phone` (string)
- `city` (string)
- `country` (string)

#### `contact` optional keys

- `region` (string)
- `postal_code` (string)
- `linkedin_url` (string URL)
- `portfolio_url` (string URL)
- `github_url` (string URL)

#### `eligibility` required keys

- `work_authorization` (`citizen` | `permanent_resident` | `visa` | `other`)
- `requires_sponsorship` (bool)

#### `eligibility` optional keys

- `authorized_countries` (array of strings)
- `clearance_level` (string)

#### Optional `preferences_overrides`

- `remote_preference`
- `max_commute_minutes`
- `relocation_willing`
- `salary_min`
- `salary_currency`

### `config/runtime.local.toml`

#### Purpose

Control runtime behavior, OpenAI model selection, pacing, retries, and artifact paths.

#### Required top-level keys

- `schema_version` (int)
- `openai` (table)
- `runtime` (table)
- `pacing` (table)
- `artifacts` (table)

#### `openai` required keys

- `model_reasoning` (string)
- `model_vision` (string)
- `embedding_model` (string)
- `max_output_tokens` (int)

#### `openai` optional keys

- `temperature` (float 0.0-1.0)
- `timeout_seconds` (int)

#### `runtime` required keys

- `max_parallel_runs` (int >= 1)
- `checkpoint_every_action` (bool)
- `pause_on_low_confidence` (bool)
- `low_confidence_threshold` (float 0.0-1.0)

#### `runtime` optional keys

- `max_steps_per_run` (int)
- `allow_submit_without_manual_review` (bool)

#### `pacing` required keys

- `default_action_delay_ms` (int >= 0)
- `navigation_timeout_ms` (int >= 1000)
- `retry_backoff_base_ms` (int >= 100)
- `retry_max_attempts` (int >= 1)

#### `pacing` optional keys

- `domain_overrides` (table)

#### `artifacts` required keys

- `base_dir` (string path)
- `screenshots_dir` (string path)
- `dom_snapshots_dir` (string path)
- `traces_dir` (string path)

#### `artifacts` optional keys

- `retention_days` (int >= 1)
- `compress_traces` (bool)

#### `discovery` optional table (M2.1, informative)

- When present, supplies **defaults and safety tuning** for discovery (rate limits, max concurrency). Vendor API keys for search SHOULD prefer environment variables unless explicitly added here in a later revision.
- Example optional keys (not all required in any milestone): `default_resolution_strategy`, `max_concurrent_origin_fetches`, `user_agent_suffix`.

## Minimal Example Shapes (Informative)

```toml
schema_version = 1

[defaults]
username = ""
email = "user@example.com"
password = "REDACTED"
mfa_mode = "manual"

[portals.greenhouse]
enabled = true
email = "user@example.com"
password = "REDACTED"
```

```toml
schema_version = 1

[identity]
first_name = "Ada"
last_name = "Lovelace"

[contact]
email = "ada@example.com"
phone = "+1-555-0100"
city = "Seattle"
country = "US"

[eligibility]
work_authorization = "citizen"
requires_sponsorship = false
```

```toml
schema_version = 1

[openai]
model_reasoning = "gpt-4.1"
model_vision = "gpt-4.1"
embedding_model = "text-embedding-3-large"
max_output_tokens = 1200

[runtime]
max_parallel_runs = 1
checkpoint_every_action = true
pause_on_low_confidence = true
low_confidence_threshold = 0.65

[pacing]
default_action_delay_ms = 700
navigation_timeout_ms = 30000
retry_backoff_base_ms = 1000
retry_max_attempts = 3

[artifacts]
base_dir = "data/artifacts"
screenshots_dir = "data/artifacts/screenshots"
dom_snapshots_dir = "data/artifacts/dom"
traces_dir = "data/artifacts/traces"
```

## Security Requirements

- `*.local.toml` MUST be gitignored.
- Secret keys and passwords MUST NOT appear in logs, traces, or API responses.
- `.example.toml` files MUST use placeholder values only.
- Runtime loaders SHOULD check restrictive file permissions and warn when files are world-readable.

## Ownership and Canonicality

- `profile.local.toml` seeds profile state, but `profiles` table becomes canonical after API write.
- `portal_accounts.local.toml` remains canonical for secrets; SQL `portal_accounts_meta` stores non-secret metadata only.
- `runtime.local.toml` remains canonical for runtime tuning until explicit UI-managed settings are added in a later milestone.

## Open Questions

- Should encrypted-at-rest local config loading be added in M2 or later?
- Should `runtime.local.toml` support per-portal model overrides in M2?
- Should config schema versions include explicit migration scripts or just validation warnings in M2?

## Change Log

- Milestone 1 structure seeded by planner/reviewer agent.
- Milestone 1 baseline local config contracts completed with required keys, validation behavior, and security boundaries.
- Reviewed during final planner/reviewer reconciliation; remains approved with deferred CI/secret-scan enforcement follow-up captured in Milestone 1.
- **M2.1:** Clarified that `portal_accounts` is for application login, not discovery board configuration; documented optional `discovery` tuning table; aligned with intent-driven discovery contracts.
