# Application State Machine

## Purpose

Define the lifecycle states and legal transitions for application execution runs so runtime code, persistence, API responses, UI displays, and QA assertions all use the same semantics.

## Status

- Current status: `Draft`
- Primary drafting owner: browser automation builder agent
- Review partners: backend/data agent, frontend agent, infra/QA agent
- Reconciliation owner: planner/reviewer agent

## Scope

This document covers:

- state names
- transition rules
- terminal and non-terminal semantics
- pause and resume conditions
- failure and cancellation semantics

This document does not yet define:

- every implementation callback
- retry algorithm internals
- every sub-state or transient action detail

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

## Required Top-Level States

The initial draft should define semantics for:

- `queued`
- `running`
- `paused`
- `submitted`
- `failed`
- `cancelled`

## Required Transition Sections

The browser automation builder agent should define:

1. entry conditions for each state
2. allowed outgoing transitions
3. forbidden transitions
4. event emission expectations
5. API-visible status mapping
6. terminal-state rules

## Pause and Recovery Rules

The draft should explicitly distinguish:

- user-requested pause
- low-confidence pause
- manual-auth pause
- captcha/manual-task pause
- recovery-failed pause

## Open Questions

- Should `submitted` mean the portal accepted the submission request, or only that a confirmation condition was verified?
- Do we need `completed` separate from `submitted`, or is confirmation data enough?
- Should `failed` capture both permanent and retryable failures, with recoverability represented elsewhere?

## Change Log

- Milestone 1 structure seeded by planner/reviewer agent.
