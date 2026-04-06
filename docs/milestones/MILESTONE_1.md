# Milestone 1: Contracts and Data Foundations

## Purpose

Turn the Milestone 0 placeholders into implementation-ready draft contracts that specialist agents can use without inventing incompatible shapes.

## Status

- Current status: `Draft`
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

## Handoff Notes

- backend/data agent should draft DB/API/config first
- browser automation builder agent should draft runtime/state machine/events in parallel
- planner/reviewer agent should reconcile naming and overlap before implementation begins

## Change Log

- Initial Milestone 1 brief seeded by planner/reviewer agent.
