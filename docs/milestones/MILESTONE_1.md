# Milestone 1: Contracts and Data Foundations

## Purpose

Turn the Milestone 0 placeholders into implementation-ready draft contracts that specialist agents can use without inventing incompatible shapes.

## Status

- Current status: `Approved (Milestone 1 reconciled baseline)`
- Milestone owner: planner/reviewer agent

## Primary Owners

- planner/reviewer agent
- backend/data agent
- browser automation builder agent

## Supporting Reviewers

- frontend agent
- infra/QA agent

## Depends On

- `docs/milestones/MILESTONE_0.md`
- `docs/ownership/FILE_OWNERSHIP.md`
- `.cursor/plans/job-bot-architecture_f4c9bbe7.plan.md`

## Authoritative Documents

- `docs/contracts/CONVENTIONS.md`
- `docs/contracts/README.md`
- `docs/contracts/db/DB_SCHEMA_STUBS.md`
- `docs/contracts/api/API_CONTRACTS.md`
- `docs/contracts/runtime/RUNTIME_CONTRACTS.md`
- `docs/contracts/runtime/APPLICATION_STATE_MACHINE.md`
- `docs/contracts/events/EVENT_SCHEMAS.md`
- `docs/contracts/errors/ERROR_CODES.md`
- `docs/contracts/config/LOCAL_CONFIG_FORMATS.md`

## Deliverables

- canonical terminology and naming conventions are fixed
- each contract doc has required sections and drafting rules
- DB schema stub groups are defined
- API endpoint groups and contract template are defined
- runtime contract names and required fields are defined
- application state names and required transition sections are defined
- event envelope requirements and event families are defined
- error taxonomy structure is defined
- local config file categories and section requirements are defined

## Out of Scope

- final implementation code
- full DB migrations
- full API endpoint implementation
- finalized class definitions in Python
- comprehensive examples for every contract

## Acceptance Criteria

- specialist agents can draft within their owned docs without inventing new naming conventions
- every contract doc identifies its owner, scope, related docs, and open questions
- runtime, API, DB, and event docs cross-link cleanly
- required fields or required sections are present for every seeded contract area
- unresolved decisions are explicitly marked instead of implied

## Reconciliation Outcomes

The final planner/reviewer reconciliation resolved these cross-contract issues:

- API run resources now explicitly align with runtime `ApplicationRun` identifiers and dashboard-critical fields.
- Pagination shape is now canonical for list endpoints.
- Discovery runs have a dedicated read contract for progress tracking.
- Manual-task API contracts now exist for list/detail/resolve flows.
- SSE projection requirements now include producer/error/artifact/application/job fields when present.
- Replay cursor semantics are now explicit.
- Validation error `details` structure is now defined for `422` responses.
- Portal-auth `401` semantics are now explicitly documented as external-site auth, not local dashboard auth.
- Event envelopes now require `schema_version`.
- Contract conventions doc now conforms to the same required-section policy it enforces.

## Approved Deferred Follow-Ups

These items are accepted as post-M1 follow-up work and do not block M1 approval:

- machine-readable canonical schema artifacts for API/runtime/events
- CI hard gates for contract linting and conformance
- mandatory secret-scanning enforcement for `.example.toml`

## Follow-Up Ownership

- planner/reviewer agent:
  - reconcile future contract-breaking changes
  - approve machine-readable schema source-of-truth strategy
- backend/data agent:
  - generate machine-readable API/runtime/event schema artifacts in a later milestone
- infra/QA agent:
  - add CI contract linting, conformance gates, and secret-scan enforcement

## Handoff Notes

- backend/data agent should draft DB/API/config first
- browser automation builder agent should draft runtime/state machine/events in parallel
- planner/reviewer agent should reconcile naming and overlap before implementation begins

## Change Log

- Initial Milestone 1 brief seeded by planner/reviewer agent.
- Final Milestone 1 reconciliation approved the baseline contract set and recorded explicit deferred QA follow-ups.

## Next Milestone

- [Milestone 2: Backend, persistence, and discovery](MILESTONE_2.md) (approved)
- [Milestone 3: Browser automation runtime](MILESTONE_3.md)
- [Milestone 4: Local frontend and operator UX](MILESTONE_4.md)
