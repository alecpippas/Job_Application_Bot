# Event Schemas

## Purpose

Define the append-only event envelope and event families used for runtime execution logs, operator actions, recovery analysis, and replay-oriented debugging.

## Status

- Current status: `Draft`
- Primary drafting owners: browser automation builder agent and backend/data agent
- Review partner: infra/QA agent
- Reconciliation owner: planner/reviewer agent

## Scope

This document covers:

- top-level event envelope fields
- required event families
- producer and consumer expectations
- event linkage to runs, steps, artifacts, and error codes

This document does not yet define:

- storage engine implementation details
- retention policy
- every optional payload field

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

## Event Envelope Rules

Every event should eventually define or inherit:

- `event_id`
- `event_name`
- `occurred_at`
- `run_id`
- `step_id` when applicable
- `severity`
- `producer`
- `payload`

## Required Event Families

The initial draft should define event groups for:

- page observation events
- action execution events
- LLM decision events
- operator intervention events
- failure and recovery events
- state transition events
- artifact creation events

## Required Event Definition Template

Each event family should eventually document:

1. purpose
2. producer
3. trigger condition
4. required payload fields
5. optional payload fields
6. severity guidance
7. related error codes
8. related runtime states

## Open Questions

- Should state transitions be represented as a dedicated event family or inferred from generic run update events?
- Which event payloads should embed summaries versus only references to larger artifacts?
- Should UI streaming use the exact persisted event shape or a simplified projection?

## Change Log

- Milestone 1 structure seeded by planner/reviewer agent.
