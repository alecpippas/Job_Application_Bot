# Event Schemas

## Purpose

Define the append-only event envelope and event families used for runtime execution logs, operator actions, recovery analysis, and replay-oriented debugging.

## Status

- Current status: `Approved (Milestone 1 reconciled baseline)`
- Primary drafting owners: browser automation builder agent and backend/data agent
- Review partner: infra/QA agent
- Reconciliation owner: planner/reviewer agent

## Scope

This document is normative for:

- event envelope fields and required metadata
- canonical event family names
- payload requirements per event family
- severity and error-code linkage rules

This document is informative for:

- physical storage choices and retention policy
- stream transport implementation details
- payload compaction strategies

## Related Documents

- [Contract Conventions](../CONVENTIONS.md)
- [Runtime Contracts](../runtime/RUNTIME_CONTRACTS.md)
- [Application State Machine](../runtime/APPLICATION_STATE_MACHINE.md)
- [Error Codes](../errors/ERROR_CODES.md)
- [API Contracts](../api/API_CONTRACTS.md)

## Conventions Used

- event IDs use the `evt_` prefix
- event names use lowercase `snake_case`
- payload field names use `snake_case`
- timestamps use `_at`
- event ordering is append-only within a run stream

## Event Envelope Rules

Every persisted event MUST include:

- `schema_version` (int; M1 value is `1`)
- `event_id` (`evt_` string)
- `event_name` (canonical family/member name)
- `occurred_at` (UTC timestamp)
- `run_id` (`run_` string)
- `severity` (`debug`, `info`, `warn`, `error`)
- `producer` (component name, e.g. `runtime.coordinator`)
- `payload` (object)

Conditional required fields:

- `step_id` (`step_` string) is required for action/step-scoped events.
- `error_code` is required when `severity=error` and recommended for `warn`.
- `artifact_ids` (array of `artifact_` strings) is required when event creates or references new artifacts.

Recommended cross-link fields:

- `correlation_id` (request or workflow correlation string)
- `application_id` (`app_` string)
- `job_id` (`job_` string)

## Required Event Families

- page observation events
- action execution events
- LLM decision events
- operator intervention events
- failure and recovery events
- state transition events
- artifact creation events

## Event Family Definitions (M1)

### Page observation events

#### `page_observed`

- Purpose: append reduced page snapshot metadata each observe cycle.
- Producer: `browser.observer`
- Trigger: successful observe capture.
- Required payload fields:
  - `page_id`
  - `url`
  - `page_fingerprint`
  - `field_count`
  - `validation_message_count`
- Optional payload fields:
  - `step_indicator`
  - `active_dialog_count`
- Severity guidance: `info`
- Related error codes: none
- Related runtime states: `running`

### Action execution events

#### `action_planned`

- Purpose: record validated next action before execution.
- Producer: `runtime.planner`
- Trigger: planner emits one executable action.
- Required payload fields:
  - `action_id`
  - `action_type`
  - `target_ref`
  - `expected_postcondition`
  - `origin` (`deterministic`, `llm`, `override`)
- Optional payload fields:
  - `safety_level`
  - `idempotency_key`
- Severity guidance: `info`
- Related error codes: none
- Related runtime states: `running`

#### `action_executed`

- Purpose: record successful step execution outcome.
- Producer: `browser.executor`
- Trigger: action completes and verify passes.
- Required payload fields:
  - `action_id`
  - `step_id`
  - `action_type`
  - `outcome` (`succeeded` or `skipped`)
  - `postcondition_satisfied` (boolean)
  - `duration_ms`
- Optional payload fields:
  - `artifact_ids`
  - `new_page_fingerprint`
- Severity guidance: `info`
- Related error codes: none
- Related runtime states: `running`

#### `action_failed`

- Purpose: record failed or blocked action attempt.
- Producer: `browser.executor`
- Trigger: action execution fails or postcondition check fails.
- Required payload fields:
  - `action_id`
  - `step_id`
  - `action_type`
  - `outcome` (`failed` or `blocked`)
  - `error_code`
  - `retryable`
- Optional payload fields:
  - `error_summary`
  - `artifact_ids`
- Severity guidance: `warn` for recoverable, `error` for unrecoverable
- Related error codes: `NAVIGATION_*`, `VALIDATION_*`, `ARTIFACT_*`, `SYSTEM_INTERNAL_ERROR`
- Related runtime states: `running`, `paused`, `failed`

### LLM decision events

#### `llm_decision_made`

- Purpose: capture structured LLM decision used by planner.
- Producer: `runtime.reasoner`
- Trigger: LLM call returns validated schema.
- Required payload fields:
  - `decision_id`
  - `model`
  - `decision_type`
  - `confidence`
  - `requires_human`
  - `selected_action_type`
- Optional payload fields:
  - `token_usage`
  - `cost_estimate_usd`
  - `decision_summary`
- Severity guidance: `info`; use `warn` when `confidence` below threshold.
- Related error codes: `LLM_LOW_CONFIDENCE`
- Related runtime states: `running`, `paused`

#### `llm_decision_rejected`

- Purpose: record invalid/unusable LLM output.
- Producer: `runtime.reasoner`
- Trigger: schema validation fail or safety guard reject.
- Required payload fields:
  - `decision_id`
  - `error_code`
  - `rejection_reason`
- Optional payload fields:
  - `raw_output_artifact_id`
- Severity guidance: `warn` or `error`
- Related error codes: `LLM_OUTPUT_SCHEMA_INVALID`, `LLM_LOW_CONFIDENCE`
- Related runtime states: `running`, `paused`

### Operator intervention events

#### `manual_task_created`

- Purpose: record human task creation when run cannot continue autonomously.
- Producer: `runtime.coordinator`
- Trigger: pause path requiring user action.
- Required payload fields:
  - `task_id`
  - `task_type`
  - `reason_code`
  - `instructions`
- Optional payload fields:
  - `due_at`
  - `context_ref`
- Severity guidance: `warn`
- Related error codes: `AUTH_MFA_REQUIRED`, `CAPTCHA_*`, `MANUAL_TASKS_UNRESOLVED`
- Related runtime states: `paused`

#### `operator_action_recorded`

- Purpose: capture operator actions affecting run progression.
- Producer: `api.run_control` or `runtime.coordinator`
- Trigger: operator pause/resume/cancel/manual resolution action.
- Required payload fields:
  - `operator_action` (`pause`, `resume`, `cancel`, `resolve_manual_task`)
  - `actor` (`local_operator`)
  - `result` (`accepted`, `rejected`)
- Optional payload fields:
  - `reason_note`
  - `manual_resolution_note`
- Severity guidance: `info`; `warn` on rejected action.
- Related error codes: `RUN_TRANSITION_FORBIDDEN`, `MANUAL_TASKS_UNRESOLVED`
- Related runtime states: any non-terminal state

### Failure and recovery events

#### `recovery_attempted`

- Purpose: record automated recovery attempt and outcome.
- Producer: `runtime.recovery`
- Trigger: failed/blocked action triggers recovery flow.
- Required payload fields:
  - `recovery_id`
  - `trigger_error_code`
  - `strategy`
  - `result` (`succeeded`, `failed`)
- Optional payload fields:
  - `attempt_index`
  - `max_attempts`
- Severity guidance: `warn`
- Related error codes: `NAVIGATION_*`, `AUTH_SESSION_EXPIRED`, `RUN_CHECKPOINT_MISSING`
- Related runtime states: `running`, `paused`, `failed`

#### `run_failed`

- Purpose: terminal failure summary event.
- Producer: `runtime.coordinator`
- Trigger: transition to `failed`.
- Required payload fields:
  - `error_code`
  - `failure_stage`
  - `summary`
  - `requires_manual_intervention` (boolean)
- Optional payload fields:
  - `artifact_ids`
  - `recommended_next_action`
- Severity guidance: `error`
- Related error codes: any canonical error code
- Related runtime states: `failed`

### State transition events

#### `run_created`

- Purpose: record initial run creation before execution starts.
- Producer: `api.run_control`
- Trigger: run is persisted in `queued` state.
- Required payload fields:
  - `application_id`
  - `job_id`
  - `initial_status` (`queued`)
- Optional payload fields:
  - `requested_by`
- Severity guidance: `info`
- Related error codes: none
- Related runtime states: `queued`

#### `state_transitioned`

- Purpose: canonical transition ledger for replay and analytics.
- Producer: `runtime.coordinator`
- Trigger: every successful state change.
- Required payload fields:
  - `from_state`
  - `to_state`
  - `trigger`
  - `owner`
- Optional payload fields:
  - `pause_reason`
  - `error_code`
- Severity guidance: `info`; `warn` when transitioning into `paused`.
- Related error codes: `RUN_TRANSITION_FORBIDDEN` (for failed attempts, usually separate error event)
- Related runtime states: all

#### `run_paused`

- Purpose: explicit pause reason signal for operator tooling.
- Producer: `runtime.coordinator`
- Trigger: transition to `paused`.
- Required payload fields:
  - `pause_reason`
  - `blocking_summary`
- Optional payload fields:
  - `manual_task_ids`
  - `error_code`
- Severity guidance: `warn`
- Related error codes: `LLM_LOW_CONFIDENCE`, `AUTH_MFA_REQUIRED`, `CAPTCHA_*`, `RUN_CHECKPOINT_MISSING`
- Related runtime states: `paused`

#### `run_submitted`

- Purpose: explicit successful submission signal.
- Producer: `runtime.verifier`
- Trigger: transition to `submitted`.
- Required payload fields:
  - `confirmation_type`
  - `confirmation_value`
  - `evidence_artifact_ids`
- Optional payload fields:
  - `portal_submission_id`
- Severity guidance: `info`
- Related error codes: none
- Related runtime states: `submitted`

#### `run_cancelled`

- Purpose: explicit cancellation signal.
- Producer: `api.run_control` or `runtime.coordinator`
- Trigger: transition to `cancelled`.
- Required payload fields:
  - `cancelled_by`
  - `reason`
- Optional payload fields:
  - `note`
- Severity guidance: `info`
- Related error codes: none
- Related runtime states: `cancelled`

### Auth and captcha events

#### `auth_challenge_detected`

- Purpose: record login/session gate that requires auth handling.
- Producer: `runtime.auth`
- Trigger: login redirect, MFA gate, or auth challenge detected.
- Required payload fields:
  - `challenge_type` (`login`, `mfa`, `session_expired`)
  - `error_code`
- Optional payload fields:
  - `portal_key`
  - `auth_page_url`
- Severity guidance: `warn`
- Related error codes: `AUTH_MFA_REQUIRED`, `AUTH_SESSION_EXPIRED`, `AUTH_INVALID_CREDENTIALS`
- Related runtime states: `running`, `paused`

#### `portal_session_validated`

- Purpose: record successful portal session validation/reuse.
- Producer: `runtime.auth`
- Trigger: stored session verified as usable.
- Required payload fields:
  - `portal_key`
  - `portal_session_id`
  - `session_status` (`valid`)
- Optional payload fields:
  - `validated_at`
- Severity guidance: `info`
- Related error codes: none
- Related runtime states: `queued`, `running`

#### `portal_session_expired`

- Purpose: record session expiry requiring reauthentication.
- Producer: `runtime.auth`
- Trigger: previously valid session is no longer accepted.
- Required payload fields:
  - `portal_key`
  - `portal_session_id`
  - `error_code` (`AUTH_SESSION_EXPIRED`)
- Optional payload fields:
  - `detected_at_url`
- Severity guidance: `warn`
- Related error codes: `AUTH_SESSION_EXPIRED`
- Related runtime states: `running`, `paused`

#### `captcha_detected`

- Purpose: record CAPTCHA challenge detection.
- Producer: `runtime.captcha`
- Trigger: challenge signature detected on observed page.
- Required payload fields:
  - `challenge_id`
  - `challenge_type`
  - `requires_manual`
- Optional payload fields:
  - `image_artifact_ref`
  - `instruction_text`
- Severity guidance: `warn`
- Related error codes: `CAPTCHA_DETECTED`, `CAPTCHA_UNSUPPORTED_TYPE`
- Related runtime states: `running`, `paused`

#### `captcha_solve_attempted`

- Purpose: capture automated CAPTCHA solve attempt outcome.
- Producer: `runtime.captcha`
- Trigger: solver attempts challenge resolution.
- Required payload fields:
  - `challenge_id`
  - `result` (`succeeded`, `failed`, `escalated_manual`)
- Optional payload fields:
  - `confidence`
  - `solver_model`
- Severity guidance: `info` on success, `warn` on fail/escalation
- Related error codes: `CAPTCHA_SOLVER_FAILED`, `CAPTCHA_UNSUPPORTED_TYPE`
- Related runtime states: `running`, `paused`

### Artifact creation events

#### `artifact_created`

- Purpose: record new persisted artifacts used for debugging/replay.
- Producer: `storage.artifacts` or `runtime.coordinator`
- Trigger: screenshot/DOM/trace/checkpoint artifact persisted.
- Required payload fields:
  - `artifact_id`
  - `artifact_type` (`screenshot`, `dom_snapshot`, `trace`, `checkpoint`, `captcha_crop`, `raw_payload`)
  - `content_type`
  - `size_bytes`
- Optional payload fields:
  - `step_id`
  - `retention_hint`
- Severity guidance: `debug` for frequent artifacts, `info` for key checkpoints
- Related error codes: `ARTIFACT_UPLOAD_FAILED`
- Related runtime states: `running`, `paused`, `submitted`, `failed`

## Streaming and Replay Contract Rules

- SSE `run_event` payloads are projections of this envelope and MUST preserve `event_id` ordering within a run.
- SSE projections MUST include `schema_version`, `event_id`, `event_name`, `occurred_at`, `run_id`, `severity`, `producer`, `payload`, and any conditional `step_id`, `error_code`, `artifact_ids`, `application_id`, and `job_id` fields when present.
- Replay endpoint MUST return stable pagination using opaque `event_id`-derived cursor semantics.
- Replay `since` filtering is an exclusive lower-bound timestamp and is only used when no cursor is present.
- Event projection may omit heavy payload members only when replaced by explicit artifact references.

## Error and Severity Rules

- `severity=error` MUST include canonical `error_code`.
- Retryable failures SHOULD use `severity=warn` unless run immediately transitions to `failed`.
- Event producers MUST avoid emitting secret values in payload fields.

## Open Questions

- Should replay endpoints support server-side event-family filtering in M2, or keep filtering client-side in M1?
- Should `schema_version` eventually become per-event-family instead of global envelope versioning if schema evolution diverges?

## Change Log

- Milestone 1 structure seeded by planner/reviewer agent.
- Milestone 1 baseline completed with normative envelope rules, event family definitions, and severity/error linkage guidance. (by Browser Automation Agent)
- Final planner/reviewer reconciliation added `schema_version` and aligned SSE/replay projection requirements with API consumer needs.
