# DB Schema Stubs

## Purpose

Define the canonical relational entity set for the local application, along with baseline table boundaries, key conventions, and required stub content for Milestone 1.

## Status

- Current status: `Draft`
- Primary drafting owner: backend/data agent
- Reconciliation owner: planner/reviewer agent

## Scope

This document covers:

- canonical Postgres tables
- primary key and foreign key conventions
- lifecycle timestamps
- entity ownership boundaries between SQL, vector storage, event storage, and local artifacts

This document does not yet define:

- final SQL column types
- migration ordering
- indexes beyond placeholder intent
- performance tuning details

## Related Documents

- [Contract Conventions](../CONVENTIONS.md)
- [API Contracts](../api/API_CONTRACTS.md)
- [Runtime Contracts](../runtime/RUNTIME_CONTRACTS.md)
- [Event Schemas](../events/EVENT_SCHEMAS.md)

## Conventions Used

- table names are plural `snake_case`
- primary keys use prefixed string IDs
- foreign keys use `<resource>_id`
- timestamps use `_at`
- status and enum values use lowercase `snake_case`

## Storage Boundary Rules

- Postgres is the canonical source of truth for structured application state.
- Qdrant stores derived embeddings and semantic retrieval indexes.
- MongoDB stores append-only execution and operator event logs.
- Local artifact storage or MinIO stores files and large binary artifacts.
- The same concept should not have two competing canonical stores.

## Required Table Stub Template

Each table section in this document should eventually define:

1. table name
2. purpose
3. ownership
4. primary key
5. required foreign keys
6. required lifecycle timestamps
7. required status fields
8. notable uniqueness rules
9. related runtime or API contracts

## Required Table Groups

### Identity and Preferences

The backend/data agent should draft stubs for:

- `profiles`
- `job_preferences`
- `portal_accounts_meta`

### Applicant Materials

The backend/data agent should draft stubs for:

- `resumes`
- `resume_versions`
- `cover_letters`
- `answer_bank`

### Job Discovery

The backend/data agent should draft stubs for:

- `jobs`
- `job_rankings`
- `job_sources`

### Application Execution

The backend/data agent should draft stubs for:

- `applications`
- `application_runs`
- `application_steps`
- `manual_tasks`
- `domain_policies`

## Required Shared Fields

Unless there is a strong reason otherwise, each persisted entity should consider:

- `id`
- `created_at`
- `updated_at`
- `status` for lifecycle-managed entities
- `source` and `source_id` for imported external records

## Open Questions

- Should `applications` and `application_runs` be separate entities from the start or collapsed until runtime complexity increases?
- Should answer-bank versioning be first-class in SQL or handled later through append-only revisions?
- Which checkpoint fields belong in SQL versus artifact storage?

## Change Log

- Milestone 1 structure seeded by planner/reviewer agent.
