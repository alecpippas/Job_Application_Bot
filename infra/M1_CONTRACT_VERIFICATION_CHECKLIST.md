# Milestone 1 Contract Verification Checklist

## Use

Use this checklist as an Infra/QA quality gate before marking Milestone 1 contract work as accepted.

## Gate A: Contract Documentation Completeness

- [ ] All contract docs under `docs/contracts/` include required sections from `docs/contracts/CONVENTIONS.md`.
- [ ] Each doc has explicit `Status`, ownership attribution, and non-empty `Open Questions` (or explicit `None`).
- [ ] `docs/contracts/README.md` index includes every contract file and contains no broken links.

## Gate B: Cross-Contract Consistency

- [ ] `RunStatus` values are identical across:
  - `docs/contracts/runtime/RUNTIME_CONTRACTS.md`
  - `docs/contracts/runtime/APPLICATION_STATE_MACHINE.md`
  - `docs/contracts/api/API_CONTRACTS.md`
  - `docs/contracts/db/DB_SCHEMA_STUBS.md` (`application_runs.status`)
- [ ] All error codes referenced in API/runtime/events exist in `docs/contracts/errors/ERROR_CODES.md`.
- [ ] Event names used in API streaming/replay docs exist in `docs/contracts/events/EVENT_SCHEMAS.md`.
- [ ] Config-related API/runtime error paths map to `CONFIG_*` codes consistently.

## Gate C: Minimum Testability Requirements

- [ ] API envelope tests defined for success and error response formats.
- [ ] State transition matrix tests defined for allowed and forbidden transitions.
- [ ] Event envelope schema tests defined including conditional required fields.
- [ ] Config validation tests defined for missing file, parse errors, key absence, invalid values.
- [ ] Error-code mapping tests defined for API status and event severity semantics.
- [ ] DB contract tests defined for required columns, key constraints, and status enums.

## Gate D: Observability and Validation Hooks

- [ ] Transition telemetry includes `from_state`, `to_state`, trigger metadata.
- [ ] Pause/failure telemetry includes canonical `error_code` and diagnostic summary.
- [ ] Event stream/replay supports ordering validation by `event_id`.
- [ ] Startup config validation emits explicit key-path failure details.
- [ ] Secret redaction checks are included for logs, events, and artifacts.
- [ ] Unknown error-code and unknown event-family alerts are defined.

## Gate E: Ownership and Integration Safety

- [ ] Infra/QA changes remain inside `infra/` and `tests/`.
- [ ] No authoritative contract rewrite occurred without planner/reviewer approval.
- [ ] Contract testability addenda are communicated to doc owners for canonical merge.
- [ ] Cross-team handoff notes include risks, blockers, and unresolved validation gaps.

## Known Gaps to Track

- [ ] Event envelope does not yet require explicit `schema_version`.
- [ ] No machine-readable canonical schema bundle exists yet for API/runtime/events.
- [ ] CI enforcement for contract linting and conformance is not yet mandatory.
- [ ] Config secret scanning policy exists in docs but is not yet wired as a hard gate.

## Exit Criteria

Milestone 1 contract QA is ready when all gates A-E are checked and known gaps have owners with follow-up milestones/tasks.
