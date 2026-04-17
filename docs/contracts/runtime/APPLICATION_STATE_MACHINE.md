# Application State Machine

## Purpose

Define the lifecycle states and legal transitions for application execution runs so runtime code, persistence, API responses, UI displays, and QA assertions all use the same semantics.

## Status

- Current status: `Approved (Milestone 1 reconciled baseline + Milestone 5 control-plane resume reconciliation)`
- Primary drafting owner: browser automation builder agent
- Review partners: backend/data agent, frontend agent, infra/QA agent
- Reconciliation owner: planner/reviewer agent

## Scope

This document is normative for:

- top-level run lifecycle states
- legal and illegal transitions
- transition triggers and owners
- terminal-state behavior
- pause reason semantics

This document is informative for:

- internal callback ordering inside each transition
- retry/backoff internals
- UI styling for each state

## Related Documents

- [Contract Conventions](../CONVENTIONS.md)
- [Runtime Contracts](RUNTIME_CONTRACTS.md)
- [Event Schemas](../events/EVENT_SCHEMAS.md)
- [Error Codes](../errors/ERROR_CODES.md)
- [API Contracts](../api/API_CONTRACTS.md)

## Conventions Used

- state values use lowercase `snake_case`
- transitions should be expressed as `from_state -> to_state`
- terminal states must be explicitly marked

## State Machine Rules

- A run may only occupy one top-level state at a time.
- Every transition must have an explicit trigger and owner.
- Pause reasons should be represented separately from the top-level state name.
- Terminal states should not transition back to active states without creating a new run or an explicit recovery rule.
- All state changes SHOULD emit `state_transitioned` events.
- All transition failures MUST use canonical `RUN_*` or domain-specific error codes.

## Required Top-Level States

- `queued`
- `running`
- `paused`
- `submitted`
- `failed`
- `cancelled`

## State Definitions

### `queued` (non-terminal)

- Entry conditions:
  - Run record created and validated.
  - Required `job_id`, `application_id`, `profile_snapshot_ref`, and `resume_version_id` are present.
- Allowed outgoing transitions:
  - `queued -> running` (runtime worker starts execution)
  - `queued -> cancelled` (operator cancels before start)
- Forbidden transitions:
  - `queued -> submitted`
  - `queued -> failed` without at least one attempted start
- Event expectations:
  - `run_created`
  - `state_transitioned` to `queued`
- API-visible mapping:
  - `ApplicationRun.status=queued`

### `running` (non-terminal)

- Entry conditions:
  - Prior state is `queued` or `paused`.
  - Checkpoint/session prerequisites satisfied when resuming.
- Allowed outgoing transitions:
  - `running -> paused`
  - `running -> submitted`
  - `running -> failed`
  - `running -> cancelled`
- Forbidden transitions:
  - `running -> queued`
- Event expectations:
  - repeated `page_observed`, `action_*`, and optional `llm_decision_made`
  - `state_transitioned` on entry and exit
- API-visible mapping:
  - `ApplicationRun.status=running`

### `paused` (non-terminal)

- Entry conditions:
  - Runtime cannot continue safely or operator requested stop.
  - `pause_reason` MUST be populated.
- Allowed outgoing transitions:
  - `paused -> queued` (control plane resume: re-queue for worker after `pause_reason` cleared — see [API Contracts](../api/API_CONTRACTS.md) `POST .../resume`; worker then claims `queued -> running`)
  - `paused -> running` (resume with satisfied prerequisites when the coordinator can hand off without an intermediate `queued` persistence — implementation-dependent)
  - `paused -> failed` (manual resolution impossible or expiration)
  - `paused -> cancelled` (operator aborts)
- Forbidden transitions:
  - `paused -> submitted`
- Event expectations:
  - `run_paused`
  - optional `manual_task_created`
  - `state_transitioned`
- API-visible mapping:
  - `ApplicationRun.status=paused`
  - `pause_reason` surfaced to operator

### `submitted` (terminal)

- Entry conditions:
  - Runtime verified submission postcondition (not just button click).
  - Confirmation evidence captured (URL/text/artifact).
- Allowed outgoing transitions:
  - none
- Forbidden transitions:
  - all transitions out of `submitted`
- Event expectations:
  - `run_submitted`
  - `state_transitioned`
- API-visible mapping:
  - `ApplicationRun.status=submitted`
  - `ended_at` MUST be set

### `failed` (terminal)

- Entry conditions:
  - Runtime determined run cannot continue.
  - `failure_code` SHOULD be populated.
- Allowed outgoing transitions:
  - none
- Forbidden transitions:
  - all transitions out of `failed`
- Event expectations:
  - `run_failed`
  - `state_transitioned`
- API-visible mapping:
  - `ApplicationRun.status=failed`
  - `ended_at` MUST be set

### `cancelled` (terminal)

- Entry conditions:
  - Operator or policy cancellation for non-terminal run.
- Allowed outgoing transitions:
  - none
- Forbidden transitions:
  - all transitions out of `cancelled`
- Event expectations:
  - `run_cancelled`
  - `state_transitioned`
- API-visible mapping:
  - `ApplicationRun.status=cancelled`
  - `ended_at` MUST be set

## Legal Transition Matrix

| From | To | Allowed | Trigger | Owner | Canonical failure code when rejected |
| --- | --- | --- | --- | --- | --- |
| `queued` | `running` | yes | worker claims run | runtime coordinator | `RUN_INVALID_START_STATE` |
| `queued` | `cancelled` | yes | operator cancel | API/runtime coordinator | `RUN_TRANSITION_FORBIDDEN` |
| `running` | `paused` | yes | blocker detected or operator pause | runtime coordinator | `RUN_TRANSITION_FORBIDDEN` |
| `running` | `submitted` | yes | submission verified | runtime verifier | `RUN_TRANSITION_FORBIDDEN` |
| `running` | `failed` | yes | unrecoverable failure | runtime coordinator | `RUN_TRANSITION_FORBIDDEN` |
| `running` | `cancelled` | yes | operator/policy cancel | API/runtime coordinator | `RUN_TRANSITION_FORBIDDEN` |
| `paused` | `queued` | yes | API resume re-queues for worker (M3 D1 / M5 reconciliation) | API / control plane | `MANUAL_TASKS_UNRESOLVED` / `RUN_CHECKPOINT_MISSING` |
| `paused` | `running` | yes | resume with prerequisites met (direct handoff when no intermediate `queued`) | runtime coordinator | `MANUAL_TASKS_UNRESOLVED` / `RUN_CHECKPOINT_MISSING` |
| `paused` | `failed` | yes | resume timeout or unrecoverable block | runtime coordinator | `RUN_TRANSITION_FORBIDDEN` |
| `paused` | `cancelled` | yes | operator cancel | API/runtime coordinator | `RUN_TRANSITION_FORBIDDEN` |
| terminal (`submitted`,`failed`,`cancelled`) | any non-terminal | no | n/a | n/a | `RUN_TRANSITION_FORBIDDEN` |

## Pause and Recovery Rules

### Pause reason taxonomy

- `user_requested`: explicit operator action.
- `low_confidence`: planner confidence below threshold; includes `LLM_LOW_CONFIDENCE`.
- `manual_auth`: MFA/login gate requires operator action; includes `AUTH_MFA_REQUIRED`.
- `captcha`: unsupported/high-risk challenge or solve failure.
- `recovery_failed`: automated recovery exhausted.
- `rate_limited`: domain/global policy blocked continued execution.

### Resume prerequisites

- A valid checkpoint exists for current `run_id`.
- All required manual tasks for the run are resolved.
- Required session/auth preconditions are satisfied.
- Resume from `paused` only.

### Failure vs pause

- Use `paused` when human action can realistically unblock run.
- Use `failed` when continuation is not safe or not possible within runtime policy.

## Terminal-State Rules

- Terminal states are immutable in M1.
- Retrying after terminal state MUST create a new `application_run` record.
- Terminal transition MUST set `ended_at`.

## Event Emission Requirements

- Every successful transition MUST emit `state_transitioned` with `from_state` and `to_state`.
- Entering `paused` MUST emit `run_paused` with `pause_reason`.
- Entering `failed` SHOULD emit failure context with canonical `error_code`.
- Entering `submitted` MUST include confirmation evidence reference in payload.

## API and DB Consistency Rules

- `application_runs.status` and API `ApplicationRun.status` MUST always be one of the **Required Top-Level States** and MUST follow the **Legal Transition Matrix** (including `paused -> queued` from control-plane resume where implemented).
- `applications.status` may be a projection but MUST remain consistent (`in_progress` corresponds to run `running`/`paused`).
- Transition validation failures MUST surface as `409` with `RUN_TRANSITION_FORBIDDEN` unless a more specific code applies.

## Open Questions

- Should we add a non-terminal `awaiting_rate_limit_window` in M2, or keep rate-limit handling inside `paused` with `pause_reason=rate_limited`?
- Should `applications.status` gain a distinct `in_review` projection for paused runs in M2 UI flows?

## Change Log

- Milestone 1 structure seeded by planner/reviewer agent.
- Milestone 1 baseline completed with legal transition matrix, pause taxonomy, and event/API/DB consistency requirements.
- Reviewed during final planner/reviewer reconciliation; no additional state-transition changes required for M1 approval.
- **Milestone 5:** Reconciled M3 D1 — `paused -> queued` allowed for `POST /api/application-runs/{run_id}/resume` (re-queue for worker); updated matrix and `paused` transition list; cross-linked [API Contracts](../api/API_CONTRACTS.md).
