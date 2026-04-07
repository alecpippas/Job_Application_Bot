# Runtime Contracts

## Purpose

Define canonical runtime model contracts shared by the Python run coordinator, browser automation worker, recovery logic, and API/event projections.

## Status

- Current status: `Approved (Milestone 1 reconciled baseline)`
- Primary drafting owner: browser automation builder agent
- Review partners: backend/data agent and frontend agent
- Reconciliation owner: planner/reviewer agent

## Scope

This document is normative for:

- runtime contract names and required field catalogs
- runtime enum values used across runtime, API, and event layers
- invariants required for deterministic pause/resume behavior
- ownership boundaries between runtime snapshots, persisted rows, and artifacts

This document is informative for:

- Python class implementation details
- serialization framework choices
- storage-level indexing and partitioning

## Related Documents

- [Contract Conventions](../CONVENTIONS.md)
- [Application State Machine](APPLICATION_STATE_MACHINE.md)
- [Event Schemas](../events/EVENT_SCHEMAS.md)
- [Error Codes](../errors/ERROR_CODES.md)
- [DB Schema Stubs](../db/DB_SCHEMA_STUBS.md)
- [API Contracts](../api/API_CONTRACTS.md)

## Conventions Used

- contract type names use `PascalCase`
- serialized fields use `snake_case`
- IDs use stable string prefixes from conventions
- status values MUST match [Application State Machine](APPLICATION_STATE_MACHINE.md)
- timestamps are UTC RFC3339 strings in API/event projections

## Ownership Rules

- This doc owns runtime model shapes and invariants.
- [Application State Machine](APPLICATION_STATE_MACHINE.md) owns legal transitions.
- [Event Schemas](../events/EVENT_SCHEMAS.md) owns event envelope and event payload contracts.
- [DB Schema Stubs](../db/DB_SCHEMA_STUBS.md) owns SQL table layout.

## Shared Runtime Enums (M1)

### `RunStatus`

- Allowed values: `queued`, `running`, `paused`, `submitted`, `failed`, `cancelled`
- Must align 1:1 with `application_runs.status`.

### `PauseReason`

- Allowed values: `user_requested`, `low_confidence`, `manual_auth`, `captcha`, `recovery_failed`, `rate_limited`
- Applies only when `status=paused`.

### `ActionType`

- Allowed values: `goto_url`, `click`, `type_text`, `select_option`, `set_checkbox`, `upload_file`, `wait_for`, `extract_text`, `submit_form`

### `ActionSafetyLevel`

- Allowed values: `safe`, `guarded`, `sensitive`
- `sensitive` actions require a postcondition check before any further state-changing action.

### `StepOutcome`

- Allowed values: `succeeded`, `failed`, `skipped`, `blocked`
- Must align with `application_steps.outcome`.

### `PortalSessionStatus`

- Allowed values: `unknown`, `valid`, `expired`, `invalid`
- Must align with `portal_accounts_meta.session_status`.

## Runtime Contract Definitions

### `ObservedPage`

- Purpose: normalized DOM-first snapshot used by planner, executor, and verifier.
- Producer: browser observer.
- Consumer: planner, executor, verifier, event projection layer.
- Required fields:
  - `page_id` (`page_` string)
  - `run_id` (`run_` string)
  - `url` (string)
  - `title` (string)
  - `visible_sections` (array of section summary objects with stable `section_key`)
  - `form_fields` (array of `FormField`)
  - `action_targets` (array of actionable target refs)
  - `validation_messages` (array of visible validation summaries)
  - `page_fingerprint` (stable hash from reduced DOM shape)
  - `captured_at` (timestamp)
- Optional fields:
  - `step_indicator` (string)
  - `active_dialogs` (array)
  - `raw_dom_artifact_id` (`artifact_` string)
  - `screenshot_artifact_id` (`artifact_` string)
- Invariants:
  - `page_fingerprint` MUST be derived from reduced/non-secret structure.
  - Secrets/credential values MUST NOT be embedded in `validation_messages` or sections.
  - Full raw DOM belongs in artifact storage and is linked by artifact ID.
- Related states: `running`, `paused`
- Related events: `page_observed`, `artifact_created`

### `FormField`

- Purpose: normalized representation of one visible or conditionally visible input field.
- Producer: browser observer field extractor.
- Consumer: deterministic mapper, LLM resolver, validation checker.
- Required fields:
  - `field_id` (`field_` string, stable for current page snapshot)
  - `label` (string)
  - `field_type` (enum: `text`, `textarea`, `email`, `phone`, `number`, `date`, `select`, `radio`, `checkbox`, `file`, `unknown`)
  - `required` (boolean)
  - `visible` (boolean)
  - `current_value` (string or null; redacted where needed)
  - `options` (array of option labels/values, empty allowed)
  - `locator_hint` (object containing deterministic selector hints)
- Optional fields:
  - `help_text` (string)
  - `placeholder` (string)
  - `aria_description` (string)
  - `group_label` (string)
- Invariants:
  - `field_type=unknown` is allowed but MUST trigger conservative planning.
  - `required=true` implies field must be satisfied before submit action.
- Related states: `running`, `paused`
- Related events: `page_observed`, `llm_decision_made`

### `ApplicationAction`

- Purpose: single executable step validated against latest observation before execution.
- Producer: deterministic planner or LLM-assisted planner (post-validation).
- Consumer: action executor, step logger, recovery engine.
- Required fields:
  - `action_id` (`act_` string)
  - `run_id` (`run_` string)
  - `step_id` (`step_` string)
  - `action_type` (`ActionType`)
  - `target_ref` (string or structured locator ref)
  - `input_value` (string/object/null depending on type)
  - `expected_postcondition` (structured condition)
  - `safety_level` (`ActionSafetyLevel`)
  - `planned_at` (timestamp)
- Optional fields:
  - `origin` (enum: `deterministic`, `llm`, `override`)
  - `idempotency_key` (string)
  - `retryable` (boolean)
- Invariants:
  - Exactly one action is executed per plan cycle (`observe -> reason -> act -> verify`).
  - `target_ref` must resolve on the latest `ObservedPage` or action is invalid.
  - `submit_form` must have an explicit non-empty `expected_postcondition`.
- Related states: `running`
- Related events: `action_planned`, `action_executed`, `action_failed`

### `ApplicationRun`

- Purpose: canonical runtime execution contract for one attempt to apply to one job.
- Producer: run coordinator.
- Consumer: runtime loop, API read models, UI status views.
- Required fields:
  - `run_id` (`run_` string)
  - `application_id` (`app_` string)
  - `job_id` (`job_` string)
  - `profile_id` (`profile_` string)
  - `resume_version_id` (`resume_ver_` string)
  - `status` (`RunStatus`)
  - `pause_reason` (`PauseReason` or null)
  - `failure_code` (error code or null)
  - `current_step_id` (`step_` string or null)
  - `profile_snapshot_ref` (artifact or snapshot reference)
  - `started_at` (timestamp or null while queued)
  - `ended_at` (timestamp or null)
  - `last_checkpoint_at` (timestamp or null)
  - `updated_at` (timestamp)
- Optional fields:
  - `domain_policy_id` (`policy_` string)
  - `portal_session_id` (`portal_` string)
  - `submission_artifact_id` (`artifact_` string)
- Invariants:
  - `status` MUST be one of top-level state-machine states.
  - `pause_reason` MUST be non-null only when `status=paused`.
  - `ended_at` MUST be set for terminal states and null for non-terminal states.
  - `failure_code` SHOULD be populated when `status=failed` and MAY be set for paused errors.
- Related states: all top-level states
- Related events: `state_transitioned`, `run_paused`, `run_failed`, `run_submitted`

### `FailureReport`

- Purpose: normalized failure payload for paused/failed runs and diagnostic surfaces.
- Producer: runtime recovery/error handler.
- Consumer: operator UI, retry policy engine, QA/replay tooling.
- Required fields:
  - `failure_id` (`fail_` string)
  - `run_id` (`run_` string)
  - `error_code` (must exist in [Error Codes](../errors/ERROR_CODES.md))
  - `failure_stage` (enum: `observe`, `reason`, `act`, `verify`, `checkpoint`, `resume`)
  - `summary` (string)
  - `requires_manual_intervention` (boolean)
  - `captured_at` (timestamp)
- Optional fields:
  - `step_id` (`step_` string)
  - `artifact_ids` (array of `artifact_` strings)
  - `recommended_next_action` (string)
- Invariants:
  - `error_code` MUST be canonical and stable.
  - `summary` must be sanitized; no secrets.
- Related states: `paused`, `failed`
- Related events: `recovery_attempted`, `run_failed`, `run_paused`

### `CaptchaChallenge`

- Purpose: represent detected CAPTCHA challenge and solve/escalation decision.
- Producer: captcha detector/solver.
- Consumer: runtime coordinator, manual task creation flow.
- Required fields:
  - `challenge_id` (`captcha_` string)
  - `run_id` (`run_` string)
  - `challenge_type` (enum: `recaptcha`, `hcaptcha`, `image_text`, `slider`, `unknown`)
  - `page_ref` (`page_` string)
  - `image_artifact_ref` (`artifact_` string or null when unavailable)
  - `instruction_text` (string)
  - `confidence` (number `0.0` to `1.0`)
  - `requires_manual` (boolean)
- Optional fields:
  - `proposed_solution` (structured object)
  - `solver_model` (string)
- Invariants:
  - `requires_manual=true` MUST cause transition to `paused`.
  - `confidence < 0.65` SHOULD set `requires_manual=true`.
- Related states: `running`, `paused`
- Related events: `captcha_detected`, `captcha_solve_attempted`, `manual_task_created`

### `PortalSession`

- Purpose: contract for reusable portal auth/session state references.
- Producer: auth/session manager.
- Consumer: runtime bootstrap, login recovery, session validator.
- Required fields:
  - `portal_session_id` (`portal_` string)
  - `portal_key` (string; stable domain/portal key)
  - `account_ref` (string; references local account metadata, never raw secret)
  - `storage_state_ref` (`artifact_` string)
  - `last_validated_at` (timestamp or null)
  - `session_status` (`PortalSessionStatus`)
- Optional fields:
  - `expires_at` (timestamp or null)
  - `last_auth_error_code` (error code or null)
- Invariants:
  - Secret material MUST remain outside contract payloads.
  - `session_status=expired|invalid` requires reauth before protected actions.
- Related states: `queued`, `running`, `paused`
- Related events: `portal_session_validated`, `portal_session_expired`, `auth_challenge_detected`

## Contract Integration Rules

- API `ApplicationRun.id` is the serialized projection of runtime `ApplicationRun.run_id`.
- API run resources MUST include `profile_id`, `resume_version_id`, and `last_checkpoint_at` from this contract so operator views do not depend on hidden runtime-only joins.
- `ApplicationRun.status` MUST match the state machine and API run resource.
- Step-level action execution MUST produce events conforming to [Event Schemas](../events/EVENT_SCHEMAS.md).
- Any non-success action outcome SHOULD include canonical `error_code` values.
- Runtime contracts MUST be deterministic-first; LLM-originated content is advisory until validated against current observation.

## Open Questions

- Should `profile_snapshot_ref` be formalized as `artifact_id` only, or allow non-artifact storage references in M2?
- Should `PauseReason.rate_limited` be split into domain/global variants in M2 while preserving API compatibility?

## Change Log

- Milestone 1 structure seeded by planner/reviewer agent.
- Milestone 1 baseline completed with normative field catalogs, enums, invariants, and cross-doc integration rules.
- Final planner/reviewer reconciliation aligned runtime run projections with API run resource requirements.
