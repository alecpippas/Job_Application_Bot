# Error Codes

## Purpose

Define a stable, cross-layer error taxonomy used by backend services, browser runtime, event logs, and UI surfaces.

## Status

- Current status: `Draft`
- Primary drafting owners: backend/data agent and browser automation builder agent
- Review partners: frontend agent and infra/QA agent
- Reconciliation owner: planner/reviewer agent

## Scope

This document covers:

- error family naming
- code formatting rules
- category ownership
- mapping expectations for API, runtime, and event consumers

This document does not yet define:

- every leaf-level code
- final HTTP status mapping
- final user-facing message text

## Related Documents

- [Contract Conventions](../CONVENTIONS.md)
- [API Contracts](../api/API_CONTRACTS.md)
- [Runtime Contracts](../runtime/RUNTIME_CONTRACTS.md)
- [Event Schemas](../events/EVENT_SCHEMAS.md)

## Conventions Used

- codes use `SCREAMING_SNAKE_CASE`
- codes begin with a stable family prefix
- codes should be durable even if message wording changes

## Error Code Rules

- Each code should map to one primary failure category.
- Codes should be implementation-agnostic where possible.
- API contracts may map many codes to the same HTTP status, but the code itself must remain specific.
- User-facing messages should be separate from the code and may vary by context.

## Required Error Families

The initial draft should define at least:

- `AUTH_*`
- `CAPTCHA_*`
- `NAVIGATION_*`
- `VALIDATION_*`
- `LLM_*`
- `SYSTEM_*`

The draft should also evaluate whether these are needed:

- `CONFIG_*`
- `DISCOVERY_*`
- `ARTIFACT_*`
- `RATE_LIMIT_*`

## Required Error Definition Template

Each error code entry should eventually define:

1. code
2. family
3. meaning
4. likely producer
5. retryability
6. API mapping
7. user-visible handling guidance

## Open Questions

- Should retryability be embedded directly in the taxonomy or maintained in a separate recovery mapping?
- Should portal-specific errors remain generic or support subcodes later?
- How much distinction do we need between recoverable validation failure and unrecoverable system failure?

## Change Log

- Milestone 1 structure seeded by planner/reviewer agent.
