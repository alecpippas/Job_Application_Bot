# Contracts and Schemas

Authoritative documentation for build-agent contracts and runtime/application contracts.

## Purpose

- define stable interfaces before implementation
- provide a shared drafting framework for specialist agents
- minimize drift across backend, runtime, frontend, and QA work

## Status

- Current status: `Approved (Milestone 1 reconciled baseline)`
- This index and the linked docs now reflect the final Milestone 1 reconciliation pass.

## Scope

This folder owns the normative contract documentation for:

- persisted data shapes
- API request and response shapes
- runtime contract models
- state transitions
- event envelopes
- error codes
- local config formats

## Related Documents

- [Contract Conventions](CONVENTIONS.md)
- [File Ownership](../ownership/FILE_OWNERSHIP.md)
- [Project Plan](../../.cursor/plans/job-bot-architecture_f4c9bbe7.plan.md)

## Conventions Used

- type names use `PascalCase`
- serialized fields use `snake_case`
- states use lowercase `snake_case`
- error codes use `SCREAMING_SNAKE_CASE`

## Authoring Rules

- Each contract doc should state whether it is `Draft` or `Approved`.
- Normative definitions should appear before examples.
- Shared terms should follow [Contract Conventions](CONVENTIONS.md).
- If two docs touch the same concept, only one should own the canonical definition and the other should link to it.

## Index

- [Contract Conventions](CONVENTIONS.md)
- [DB Schema Stubs](db/DB_SCHEMA_STUBS.md)
- [API Contracts](api/API_CONTRACTS.md)
- [Runtime Contracts](runtime/RUNTIME_CONTRACTS.md)
- [Application State Machine](runtime/APPLICATION_STATE_MACHINE.md)
- [Event Schemas](events/EVENT_SCHEMAS.md)
- [Error Codes](errors/ERROR_CODES.md)
- [Local Config Formats](config/LOCAL_CONFIG_FORMATS.md)

## Open Questions

- Should approved contract docs later be mirrored as machine-readable schema files under `backend/contracts/`?
- Should API examples become normative fixtures once endpoint shapes stabilize?

## Change Log

- Initial Milestone 1 seeding structure added by planner/reviewer agent.
- Final Milestone 1 reconciliation approved baseline contract set and added cross-doc alignment updates.
