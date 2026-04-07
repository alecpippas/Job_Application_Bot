# Milestone 1 Contract QA Notes

## Purpose

This document translates Milestone 1 contract docs into Infra/QA acceptance and validation requirements without changing authoritative contract files.

## Scope and Ownership

- Milestone target: `docs/milestones/MILESTONE_1.md`
- Contract source set: all files under `docs/contracts/`
- QA ownership boundary: `tests/` and `infra/` only
- Canonical contract ownership remains with planner/reviewer and designated feature owners

## Mapping to Milestone 1 Acceptance Criteria

### AC1: Specialist agents can implement without inventing conventions

- Verify all contract docs follow `docs/contracts/CONVENTIONS.md` naming and section requirements.
- Verify cross-doc links exist for API <-> runtime <-> events <-> errors <-> DB.
- Verify key enum/state names are consistent across docs.

### AC2: Every contract doc identifies owner, scope, related docs, open questions

- Validate presence of: `Purpose`, `Status`, `Scope`, `Related Documents`, `Conventions Used`, `Open Questions`, `Change Log`.
- Fail QA review when required sections are missing from any contract doc.

### AC3: Runtime, API, DB, and event docs cross-link cleanly

- Validate references among `API_CONTRACTS`, `RUNTIME_CONTRACTS`, `APPLICATION_STATE_MACHINE`, `EVENT_SCHEMAS`, `ERROR_CODES`, `DB_SCHEMA_STUBS`.
- Validate referenced code names exist in the linked doc (e.g., each API error code is defined in error taxonomy).

### AC4: Required fields/sections exist for seeded contract areas

- Validate required field catalogs exist in each schema-bearing doc.
- Validate each endpoint group, state definition, event family, and table stub includes required minima.

### AC5: Unresolved decisions are explicit

- Validate each doc has non-empty `Open Questions` or an explicit `None` marker.
- Validate unresolved values are marked as open items, not hidden in prose.

## Contract-by-Contract Acceptance and Validation Notes

### `docs/contracts/README.md`

- Acceptance notes:
  - Must remain the single index of normative contract docs.
  - Must include current status and authoring rules.
- Testability requirements:
  - Add CI check that every linked file path resolves.
  - Add drift check that index list equals actual known contract docs.
- Validation hooks:
  - Link integrity linter.
  - "Missing index entry" detector for new contract docs.

### `docs/contracts/CONVENTIONS.md`

- Acceptance notes:
  - Naming standards must remain unique source for naming constraints.
  - Required section policy must align with all contract docs.
- Testability requirements:
  - Add lint rules that parse heading presence and naming regex examples.
  - Add cross-doc policy checker to enforce required sections.
- Validation hooks:
  - Contract style linter output as CI artifact.
  - Section-completeness report.

### `docs/contracts/db/DB_SCHEMA_STUBS.md`

- Acceptance notes:
  - Canonical table stubs define required columns, statuses, and key constraints.
  - Prefix map and FK rules establish identity and integrity expectations.
- Testability requirements:
  - Table contract tests must validate required columns and enum values in migrations/models.
  - Referential integrity tests must cover disallowed deletes and required parent-child relations.
  - Prefix conformance tests must validate ID generation rules per entity.
- Validation hooks:
  - Schema snapshot diff in CI.
  - DB contract test report for FK and uniqueness constraints.

### `docs/contracts/api/API_CONTRACTS.md`

- Acceptance notes:
  - All non-stream endpoints must use required success/error envelope.
  - Required endpoint groups establish minimum integration surface.
- Testability requirements:
  - Contract tests for response envelope shape (`data`, `error`, `meta.request_id`, `meta.timestamp`).
  - Endpoint-level status-code and error-code assertions for documented failures.
  - SSE contract tests for `run_event`, ordering, and `Last-Event-ID` resume behavior.
- Validation hooks:
  - OpenAPI-to-contract conformance report (route and method parity).
  - API replay fixtures for representative success and failure responses.

### `docs/contracts/runtime/RUNTIME_CONTRACTS.md`

- Acceptance notes:
  - Runtime model contracts and invariants are normative for run loop behavior.
  - Shared enums must stay aligned with state machine and DB projections.
- Testability requirements:
  - Contract model tests for required fields and enum domains.
  - Invariant tests (e.g., `pause_reason` only when `status=paused`, terminal `ended_at` behavior).
  - Sanitization tests that prohibit secrets in summaries/validation text fields.
- Validation hooks:
  - Runtime schema validation logs.
  - Invariant violation counters per run.

### `docs/contracts/runtime/APPLICATION_STATE_MACHINE.md`

- Acceptance notes:
  - Legal transitions and terminal immutability are canonical.
  - Pause/recovery prerequisites must be consistently enforced.
- Testability requirements:
  - State transition matrix tests for allowed and forbidden transitions.
  - Resume precondition tests for checkpoint and manual-task dependencies.
  - Terminal state immutability tests requiring new run creation for retry.
- Validation hooks:
  - `state_transitioned` event audit with `from_state` and `to_state`.
  - Transition rejection telemetry keyed by `RUN_*` codes.

### `docs/contracts/events/EVENT_SCHEMAS.md`

- Acceptance notes:
  - Event envelope fields are mandatory for persisted and streamed events.
  - Event family payload minima are required for replay and diagnostics.
- Testability requirements:
  - Envelope schema tests (mandatory keys, conditional keys for `step_id`, `error_code`, `artifact_ids`).
  - Event family payload validation tests for all defined families.
  - Ordering and cursor replay tests by `event_id`.
- Validation hooks:
  - Event schema validation failures surfaced as QA metrics.
  - Event completeness checks for required runtime milestones (create, transition, terminal).

### `docs/contracts/errors/ERROR_CODES.md`

- Acceptance notes:
  - Error taxonomy is the single canonical code list.
  - Retryability and HTTP mapping require consistent API/runtime behavior.
- Testability requirements:
  - Static checks that all referenced error codes in API/runtime/events are declared here.
  - Contract tests ensuring `severity=error` events include canonical codes.
  - API tests validating code-to-status mapping for known failures.
- Validation hooks:
  - Unknown error-code detector in logs/events.
  - Code family usage dashboard (`RUN_*`, `AUTH_*`, etc.).

### `docs/contracts/config/LOCAL_CONFIG_FORMATS.md`

- Acceptance notes:
  - Required local file set and key-level requirements define startup contract.
  - Secret-handling and gitignore behavior are normative security boundaries.
- Testability requirements:
  - Config parser tests for required keys, enum bounds, and numeric constraints.
  - Negative tests for missing file, parse error, required-key absence, invalid values.
  - CI scan for accidental secrets in `.example.toml`.
- Validation hooks:
  - Startup validation report with explicit failing key path.
  - Redaction checks ensuring secrets do not appear in logs/events.

## Integration Gap and Conflict Notes

- Ownership gap:
  - Contract docs are owned outside Infra/QA; testability requirements must be tracked as addenda until approved into canonical docs.
- Cross-contract risk:
  - `application_runs.status`, API run status, and state-machine values must be asserted together; drift is likely without one shared enum test source.
- Observability gap:
  - Event envelope now includes `schema_version`, but replay tooling still needs version guards once machine-readable schemas are generated.
- Validation gap:
  - API contract describes envelope and errors, but no committed machine-readable contract artifact exists yet.
- Security gap:
  - Config docs require redaction and template secret scanning, but no mandatory QA gate is yet specified in `infra/`.

## Required QA Deliverables from This Review

- `infra/M1_CONTRACT_VERIFICATION_CHECKLIST.md` must be used as release gate for Milestone 1 acceptance.
- Add contract-validation tests in later implementation milestones under:
  - `tests/contracts/`
  - `tests/integration/`
  - `tests/recovery/`
- Add CI jobs to run contract lint, API envelope tests, event schema tests, and config secret scans before milestone signoff.
