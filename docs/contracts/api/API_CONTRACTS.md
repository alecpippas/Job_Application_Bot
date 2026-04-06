# API Contracts

## Purpose

Define the public local API surface between the Python backend and the local operator UI, as well as any internal clients that should follow the same transport contracts.

## Status

- Current status: `Draft`
- Primary drafting owner: backend/data agent
- Review partner: frontend agent
- Reconciliation owner: planner/reviewer agent

## Scope

This document covers:

- HTTP endpoint groups
- request and response envelope rules
- path naming and resource conventions
- streaming endpoint contracts
- error propagation rules

This document does not yet define:

- final auth headers, because the first version is local-only
- every field shape for each resource
- implementation framework details

## Related Documents

- [Contract Conventions](../CONVENTIONS.md)
- [DB Schema Stubs](../db/DB_SCHEMA_STUBS.md)
- [Runtime Contracts](../runtime/RUNTIME_CONTRACTS.md)
- [Event Schemas](../events/EVENT_SCHEMAS.md)
- [Error Codes](../errors/ERROR_CODES.md)

## Conventions Used

- routes use resource-oriented nouns
- path parameters use `{resource_id}` style
- serialized fields use `snake_case`
- error responses must use stable error codes from the error taxonomy

## API Design Rules

- Prefer explicit resources over RPC-style verbs unless the action is truly procedural.
- Use `GET`, `POST`, `PATCH`, and `DELETE` according to resource semantics.
- Long-running actions such as application execution should return a stable run resource rather than blocking.
- Streaming endpoints should document event shape ownership and retry behavior.

## Required Endpoint Contract Template

Each endpoint group or endpoint entry should eventually define:

1. purpose
2. method
3. path
4. request body shape
5. query parameter shape
6. success response shape
7. error codes
8. side effects
9. emitted events or follow-up polling targets

## Required Endpoint Groups

### Profile and Preferences

The backend/data agent should define contracts for:

- profile read and update
- job preference read and update
- portal account metadata visibility

### Applicant Materials

The backend/data agent should define contracts for:

- resume list and upload
- resume version selection
- cover-letter management
- answer-bank CRUD

### Job Discovery

The backend/data agent should define contracts for:

- discovery run trigger
- discovered job listing
- filtering and ranking query parameters
- queueing jobs for application

### Application Runs

The backend/data agent should define contracts for:

- `start`
- `pause`
- `resume`
- `cancel`
- run detail fetch
- active run listing

### Logs and Streaming

The backend/data agent and frontend agent should align on:

- event stream endpoint shape
- replay endpoint shape
- screenshot or artifact fetch conventions

## Baseline Response Rules

The doc should explicitly decide later whether responses are:

- direct resource payloads
- or envelope-based with top-level `data`, `error`, and `meta`

Until then, agents should not hard-code a transport wrapper assumption.

## Open Questions

- Should SSE be the default live stream transport, with WebSocket reserved for future interactivity?
- Should run-control actions remain action endpoints or become state-patch operations on `application_runs`?
- Which artifact fetches need signed URLs versus direct local paths hidden behind the API?

## Change Log

- Milestone 1 structure seeded by planner/reviewer agent.
