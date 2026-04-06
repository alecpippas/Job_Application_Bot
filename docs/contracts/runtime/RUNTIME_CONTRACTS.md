# Runtime Contracts

## Purpose

Define the canonical runtime contract models shared by the Python application runner, browser automation layer, recovery logic, event logger, and any downstream UI consumers.

## Status

- Current status: `Draft`
- Primary drafting owner: browser automation builder agent
- Review partners: backend/data agent and frontend agent
- Reconciliation owner: planner/reviewer agent

## Scope

This document covers:

- core runtime model names
- required fields for runtime contracts
- ownership boundaries between runtime snapshots, persisted entities, and event payloads
- minimum data needed for pause/resume and human intervention

This document does not yet define:

- exact Python class definitions
- every optional field
- model serialization library details

## Related Documents

- [Contract Conventions](../CONVENTIONS.md)
- [Application State Machine](APPLICATION_STATE_MACHINE.md)
- [Event Schemas](../events/EVENT_SCHEMAS.md)
- [Error Codes](../errors/ERROR_CODES.md)
- [DB Schema Stubs](../db/DB_SCHEMA_STUBS.md)

## Conventions Used

- named contracts use `PascalCase`
- serialized fields use `snake_case`
- IDs use prefixed string identifiers
- runtime states must align with the application state machine doc

## Ownership Rules

- This doc owns the canonical shape of runtime models.
- The state machine doc owns transitions and state semantics.
- The event schemas doc owns event envelope structure.
- The DB schema doc owns persisted table layout even when field names overlap.

## Required Runtime Contract Template

Each runtime contract section should eventually define:

1. purpose
2. producer
3. consumer
4. required fields
5. optional fields
6. invariants
7. related states
8. related events

## Required Runtime Contracts

### `ObservedPage`

Required fields to define later:

- `page_id`
- `url`
- `title`
- `visible_sections`
- `form_fields`
- `action_targets`
- `validation_messages`
- `page_fingerprint`
- `captured_at`

### `FormField`

Required fields to define later:

- `field_id`
- `label`
- `field_type`
- `required`
- `visible`
- `current_value`
- `options`
- `locator_hint`

### `ApplicationAction`

Required fields to define later:

- `action_id`
- `action_type`
- `target_ref`
- `input_value`
- `expected_postcondition`
- `safety_level`

### `ApplicationRun`

Required fields to define later:

- `run_id`
- `job_id`
- `status`
- `current_step_id`
- `profile_snapshot_ref`
- `resume_version_id`
- `started_at`
- `updated_at`

### `FailureReport`

Required fields to define later:

- `failure_id`
- `run_id`
- `error_code`
- `failure_stage`
- `summary`
- `requires_manual_intervention`
- `captured_at`

### `CaptchaChallenge`

Required fields to define later:

- `challenge_id`
- `challenge_type`
- `page_ref`
- `image_artifact_ref`
- `instruction_text`
- `confidence`
- `requires_manual`

### `PortalSession`

Required fields to define later:

- `portal_session_id`
- `portal_key`
- `account_ref`
- `storage_state_ref`
- `last_validated_at`
- `session_status`

## Open Questions

- Should `ObservedPage` include both reduced and raw representations, or should raw snapshots always live in artifact storage only?
- Should `ApplicationAction` include retry policy hints, or should retry stay outside the contract?
- Which runtime contract fields should be directly visible to the frontend versus exposed only through API projections?

## Change Log

- Milestone 1 structure seeded by planner/reviewer agent.
