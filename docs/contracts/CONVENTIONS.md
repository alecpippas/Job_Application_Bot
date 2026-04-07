# Contract Conventions

## Purpose

Define the authoring rules and naming standards for all files in `docs/contracts/`.

## Status

- Current status: `Approved (Milestone 1 reconciled baseline)`
- Owner: planner/reviewer agent

## Scope

This document is normative for:

- contract authoring standards
- canonical naming and identifier rules
- cross-document precedence and linking rules
- minimum required sections for contract docs

This document is informative for:

- future machine-readable schema generation details
- document automation and linting implementation details

## Related Documents

- [Contracts and Schemas Index](README.md)
- [File Ownership](../ownership/FILE_OWNERSHIP.md)
- [Milestone 1](../milestones/MILESTONE_1.md)

## Conventions Used

- examples in this document are informative
- rules written with `MUST`, `SHOULD`, and `MAY` are normative

## Authority and Precedence

Contract sources of truth should be interpreted in this order:

1. `docs/ownership/FILE_OWNERSHIP.md`
2. `.cursor/plans/job-bot-architecture_f4c9bbe7.plan.md`
3. this conventions document
4. the specific contract document being edited

If two contract docs conflict, the planner/reviewer agent should reconcile them before implementation proceeds.

## Document Status

Use these terms consistently:

- `Normative`: required and binding for implementation
- `Informative`: explanatory and non-binding
- `Draft`: structure exists but content is not yet approved
- `Approved`: reviewed and safe for implementation

Each contract doc should contain a short `Status` section near the top.

## Canonical Terminology

- `Entity`: a canonical persisted business object such as a job, resume, or application
- `Contract`: an agreed interface shape, behavior rule, or state rule
- `Schema`: the field-level structure of a contract or persisted object
- `Run`: a single execution instance of a discovery or application workflow
- `Checkpoint`: resumable saved execution state
- `Artifact`: a stored file or blob such as a screenshot, DOM snapshot, trace, or resume
- `Event`: an append-only record emitted during runtime or operator activity
- `State`: a named lifecycle stage for a run or entity
- `Transition`: an allowed movement from one state to another
- `Action`: one executable runtime step taken by the automation system
- `Failure`: a terminal or pausing condition that prevented normal progress
- `ManualTask`: a human-in-the-loop task created to unblock progress
- `Portal`: an external job site, ATS, or application website

## Naming Conventions

### Type and Contract Names

- Use `PascalCase` for named contract types and conceptual models.
- Examples: `ObservedPage`, `FormField`, `ApplicationRun`, `FailureReport`

### Serialized Field Names

- Use `snake_case` for JSON payload fields, persisted document fields, and config keys unless a third-party API requires otherwise.
- Examples: `job_id`, `run_status`, `requires_manual_review`

### Database Names

- Use `snake_case` for table names, columns, indexes, and constraints.
- Table names should be plural when they store collections.
- Examples: `jobs`, `application_runs`, `manual_tasks`

### Enum and State Values

- Use lowercase `snake_case`.
- Examples: `queued`, `awaiting_manual_input`, `submitted`

### Error Codes

- Use upper `SCREAMING_SNAKE_CASE` with a stable family prefix.
- Examples: `AUTH_INVALID_CREDENTIALS`, `CAPTCHA_UNSUPPORTED_TYPE`

### Path and Route Names

- Use lowercase, hyphen-free path segments where possible.
- Prefer resource-oriented paths.
- Examples: `/api/jobs`, `/api/application-runs/{run_id}`

## Identifier Conventions

- Every externally referenced resource should have a stable string ID.
- Prefer prefixed ULID-style identifiers for runtime entities and events.
- Recommended prefixes:
  - `job_`
  - `run_`
  - `step_`
  - `evt_`
  - `task_`
  - `artifact_`
  - `portal_`
- Foreign keys should be named `<resource>_id`.
- Timestamp fields should be suffixed with `_at`.

## Doc-Level Rules

- Put normative content before examples.
- Use tables for enumerations and field catalogs when possible.
- Mark open questions explicitly under `Open Questions`.
- Mark unresolved items with `TBD:` so they are searchable.
- Do not mix multiple canonical definitions of the same contract across docs.
- If a doc defines an envelope shape, other docs should reference it rather than duplicate it.

## Cross-Doc Linking Rules

- Each contract doc should include a `Related Documents` section near the top.
- Use relative markdown links to the exact contract file that owns the related concept.
- When a term is defined elsewhere, reference it instead of redefining it.
- Examples:
  - API docs should link to error codes and runtime event docs.
  - Runtime contracts should link to the state machine and event schemas.
  - DB schema docs should link to runtime contracts when persisted snapshots share names.

## Required Sections Per Contract Doc

Every contract document should include:

1. `Purpose`
2. `Status`
3. `Scope`
4. `Related Documents`
5. `Conventions Used`
6. a doc-specific normative section
7. `Open Questions`
8. `Change Log`

## Change Control

- Backend/data and browser/runtime agents may draft within their assigned areas.
- Shared contract docs are reconciled by the planner/reviewer agent before implementation is treated as final.
- Breaking contract changes must update every affected linked doc in the same review cycle.

## Open Questions

- Should these conventions later be mirrored into a machine-readable contract-lint configuration file?
- Should RFC2119-style keyword definitions be called out explicitly in M2 if contract automation increases?

## Change Log

- Initial Milestone 1 seeding added by planner/reviewer agent.
- Reconciled in final Milestone 1 approval pass to fully conform with its own required section policy.
