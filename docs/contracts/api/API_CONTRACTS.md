# API Contracts

## Purpose

Define the public local API surface between the Python backend and the local operator UI, as well as any internal clients that should follow the same transport contracts.

## Status

- Current status: `Approved (Milestone 1 baseline)`
- Primary drafting owner: backend/data agent
- Review partner: frontend agent
- Reconciliation owner: planner/reviewer agent

## Scope

This document is normative for:

- endpoint groups and canonical route paths
- request and response envelope shape
- run-control action semantics
- streaming and replay endpoint contracts
- API-facing error code usage

This document is informative for:

- implementation framework details
- pagination and caching optimizations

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

## Transport and Envelope Rules

### Base path

- All routes are rooted at `/api`.

### Request body

- `Content-Type` MUST be `application/json` for non-file bodies.
- File uploads use `multipart/form-data`.

### Success response envelope

All non-stream responses MUST use:

```json
{
  "data": {},
  "error": null,
  "meta": {
    "request_id": "req_...",
    "timestamp": "2026-04-06T00:00:00Z"
  }
}
```

### Error response envelope

All non-stream error responses MUST use:

```json
{
  "data": null,
  "error": {
    "code": "SCREAMING_SNAKE_CASE",
    "message": "human-readable summary",
    "details": {}
  },
  "meta": {
    "request_id": "req_...",
    "timestamp": "2026-04-06T00:00:00Z"
  }
}
```

### HTTP status guidance

- `200` for successful reads/updates.
- `201` for successful resource creation.
- `202` for accepted async actions.
- `400` for malformed input.
- `404` when canonical resource ID does not exist.
- `409` for state conflicts (forbidden transition, duplicate queueing).
- `422` for semantically invalid input.
- `429` for pacing/rate-limit policy rejections.
- `500` for unexpected backend/system failures.

## API Design Rules

- Prefer explicit resources over RPC-style verbs unless the action is procedural.
- Use `GET`, `POST`, `PATCH`, and `DELETE` according to resource semantics.
- Long-running operations MUST return a stable run or task resource, never block until completion.
- Streaming endpoints MUST emit ordered, append-only event projections.

## Required Endpoint Groups

### Profile and Preferences

#### `GET /api/profile`

- Purpose: fetch canonical profile.
- Success `data`: profile resource.
- Errors: `PROFILE_NOT_FOUND`, `SYSTEM_INTERNAL_ERROR`.

#### `PATCH /api/profile`

- Purpose: partial update of profile fields.
- Request fields: `full_name`, `email`, `phone`, `location_*`, `linkedin_url`, `portfolio_url`, `work_authorization`, `requires_sponsorship`.
- Success `data`: updated profile.
- Errors: `VALIDATION_REQUIRED_FIELD_MISSING`, `VALIDATION_INVALID_FORMAT`, `SYSTEM_INTERNAL_ERROR`.

#### `GET /api/job-preferences`

- Purpose: fetch active job preference set.
- Success `data`: preference resource.
- Errors: `PREFERENCE_NOT_FOUND`, `SYSTEM_INTERNAL_ERROR`.

#### `PATCH /api/job-preferences`

- Purpose: partial update of preference fields.
- Request fields: `preferred_titles`, `preferred_locations`, `remote_preference`, `employment_types`, `salary_min`, `salary_currency`, `include_keywords`, `exclude_keywords`.
- Success `data`: updated preferences.
- Errors: `VALIDATION_INVALID_ENUM`, `VALIDATION_INVALID_RANGE`, `SYSTEM_INTERNAL_ERROR`.

#### `GET /api/portal-accounts/meta`

- Purpose: list non-secret portal account metadata.
- Success `data`: array of portal account metadata rows.
- Errors: `CONFIG_FILE_MISSING`, `CONFIG_PARSE_ERROR`, `SYSTEM_INTERNAL_ERROR`.

### Applicant Materials

#### `GET /api/resumes`

- Purpose: list resumes and current default.
- Success `data`: array with embedded latest version summary.
- Errors: `SYSTEM_INTERNAL_ERROR`.

#### `POST /api/resumes/upload`

- Purpose: upload new resume artifact and create version.
- Request: multipart with `file`, `resume_name`, optional `set_default`.
- Success `data`: created `resume_version` and owning `resume_id`.
- Errors: `ARTIFACT_UPLOAD_FAILED`, `VALIDATION_UNSUPPORTED_FILE_TYPE`, `VALIDATION_FILE_TOO_LARGE`.

#### `POST /api/resumes/{resume_id}/select-version`

- Purpose: mark a resume version as selected default for new runs.
- Request fields: `resume_version_id`.
- Success `data`: updated resume selection.
- Errors: `RESUME_NOT_FOUND`, `RESUME_VERSION_NOT_FOUND`, `VALIDATION_CONFLICT`.

#### `GET /api/cover-letters`

- Purpose: list cover letters.
- Success `data`: array of cover letters.

#### `POST /api/cover-letters`

- Purpose: create cover letter entry.
- Request fields: `title`, `body_markdown`, optional `target_role_hint`, `target_company_hint`.
- Success `data`: created cover letter.
- Errors: `VALIDATION_REQUIRED_FIELD_MISSING`, `VALIDATION_MAX_LENGTH_EXCEEDED`.

#### `PATCH /api/cover-letters/{cover_letter_id}`

- Purpose: update cover letter.
- Success `data`: updated cover letter.
- Errors: `COVER_LETTER_NOT_FOUND`, `VALIDATION_INVALID_FORMAT`.

#### `DELETE /api/cover-letters/{cover_letter_id}`

- Purpose: archive cover letter.
- Success `data`: `{ "deleted": true }`.
- Errors: `COVER_LETTER_NOT_FOUND`, `VALIDATION_CONFLICT`.

#### `GET /api/answer-bank`

- Purpose: list answer bank items, optionally filtered by `question_key`.
- Query params: `question_key`, `status`, `limit`, `cursor`.
- Success `data`: paginated answer list.
- Errors: `SYSTEM_INTERNAL_ERROR`.

#### `POST /api/answer-bank`

- Purpose: create answer bank entry.
- Request fields: `question_key`, `question_text`, `answer_text`, optional `answer_format`, `source`, `confidence`.
- Success `data`: created answer item.
- Errors: `ANSWER_DUPLICATE_QUESTION_KEY`, `VALIDATION_REQUIRED_FIELD_MISSING`, `VALIDATION_MAX_LENGTH_EXCEEDED`.

#### `PATCH /api/answer-bank/{answer_id}`

- Purpose: update answer entry.
- Success `data`: updated answer item.
- Errors: `ANSWER_NOT_FOUND`, `VALIDATION_INVALID_ENUM`.

#### `DELETE /api/answer-bank/{answer_id}`

- Purpose: archive answer entry.
- Success `data`: `{ "deleted": true }`.
- Errors: `ANSWER_NOT_FOUND`.

### Job Discovery

#### `POST /api/discovery-runs`

- Purpose: trigger discovery ingestion/ranking run.
- Request fields: optional override `sources`, `max_jobs`, `dry_run`.
- Success `202 data`: `discovery_run_id`, `status`.
- Errors: `DISCOVERY_SOURCE_UNAVAILABLE`, `RATE_LIMIT_DISCOVERY_COOLDOWN`, `SYSTEM_INTERNAL_ERROR`.

#### `GET /api/jobs`

- Purpose: query discovered jobs.
- Query params: `status`, `q`, `location`, `remote`, `min_score`, `source`, `posted_after`, `limit`, `cursor`, `sort`.
- Success `data`: paginated job list with ranking summary.
- Errors: `VALIDATION_INVALID_QUERY`.

#### `POST /api/jobs/{job_id}/queue`

- Purpose: queue a job for application.
- Request fields: optional `resume_version_id`, optional `cover_letter_id`.
- Success `data`: `application_id`, `status`.
- Errors: `JOB_NOT_FOUND`, `APPLICATION_ALREADY_EXISTS`, `VALIDATION_CONFLICT`.

### Application Runs

#### `POST /api/application-runs/start`

- Purpose: create run from queued application or direct `job_id`.
- Request fields: either `application_id` or `job_id`, plus `resume_version_id`.
- Success `202 data`: `run_id`, `application_id`, `status`.
- Errors: `RUN_INVALID_START_STATE`, `RESUME_VERSION_NOT_FOUND`, `VALIDATION_REQUIRED_FIELD_MISSING`.

#### `POST /api/application-runs/{run_id}/pause`

- Purpose: user-requested pause.
- Request fields: optional `reason_note`.
- Success `data`: `run_id`, `status=paused`.
- Errors: `RUN_NOT_FOUND`, `RUN_TRANSITION_FORBIDDEN`.

#### `POST /api/application-runs/{run_id}/resume`

- Purpose: resume paused run.
- Request fields: optional `manual_resolution_note`.
- Success `202 data`: `run_id`, `status`.
- Errors: `RUN_NOT_FOUND`, `RUN_TRANSITION_FORBIDDEN`, `MANUAL_TASKS_UNRESOLVED`.

#### `POST /api/application-runs/{run_id}/cancel`

- Purpose: cancel non-terminal run.
- Success `data`: `run_id`, `status=cancelled`.
- Errors: `RUN_NOT_FOUND`, `RUN_TRANSITION_FORBIDDEN`.

#### `GET /api/application-runs/{run_id}`

- Purpose: fetch run details with latest checkpoint summary.
- Success `data`: run resource.
- Errors: `RUN_NOT_FOUND`.

#### `GET /api/application-runs`

- Purpose: list runs.
- Query params: `status`, `job_id`, `application_id`, `limit`, `cursor`, `sort`.
- Success `data`: paginated run list.

### Logs and Streaming

#### `GET /api/application-runs/{run_id}/events/stream`

- Purpose: live SSE stream for run events.
- Transport: `text/event-stream`.
- SSE event name: `run_event`.
- SSE data payload: serialized event projection from [Event Schemas](../events/EVENT_SCHEMAS.md) with fields `event_id`, `event_name`, `occurred_at`, `run_id`, `step_id`, `severity`, `payload`.
- Retry behavior: server emits `retry: 3000`; clients reconnect with `Last-Event-ID`.
- Errors: `RUN_NOT_FOUND`, `STREAM_UNAVAILABLE`.

#### `GET /api/application-runs/{run_id}/events`

- Purpose: replay/paginated historical events.
- Query params: `cursor`, `limit`, `since`, `severity`.
- Success `data`: paginated event projection list.
- Errors: `RUN_NOT_FOUND`.

#### `GET /api/artifacts/{artifact_id}`

- Purpose: fetch artifact metadata and retrieval URL.
- Success `data`: `artifact_id`, `content_type`, `size_bytes`, `download_url`.
- Errors: `ARTIFACT_NOT_FOUND`, `ARTIFACT_ACCESS_DENIED`.

## API Resource Shapes (M1 minimum)

- `Profile`: `id`, `full_name`, `email`, `phone`, `location`, `linkedin_url`, `portfolio_url`, `work_authorization`, `requires_sponsorship`, `created_at`, `updated_at`
- `JobPreference`: `id`, `profile_id`, `preferred_titles`, `preferred_locations`, `remote_preference`, `employment_types`, `salary_min`, `salary_currency`, `include_keywords`, `exclude_keywords`, `updated_at`
- `Resume`: `id`, `name`, `is_default`, `latest_version`, `status`, `updated_at`
- `Job`: `id`, `title`, `company_name`, `location_text`, `is_remote`, `canonical_url`, `status`, `ranking`, `posted_at`, `discovered_at`
- `ApplicationRun`: `id`, `application_id`, `job_id`, `status`, `pause_reason`, `failure_code`, `current_step_id`, `started_at`, `ended_at`, `updated_at`

## Contract Integration Rules

- `ApplicationRun.status` MUST use state names from [Application State Machine](../runtime/APPLICATION_STATE_MACHINE.md).
- Event stream and replay payloads MUST be projections of the [Event Schemas](../events/EVENT_SCHEMAS.md) envelope.
- Error codes MUST exist in [Error Codes](../errors/ERROR_CODES.md).
- API handlers MUST NOT return local file paths for secrets or credential files.

## Open Questions

- Should discovery runs receive a dedicated resource (`/api/discovery-runs/{id}`) in M2 for richer progress tracking?
- Should cursor pagination switch to keyset tokens per resource type to avoid shared format drift?
- Should artifacts support byte-range streaming in M2 for large traces/videos?

## Change Log

- Milestone 1 structure seeded by planner/reviewer agent.
- Milestone 1 baseline API contracts completed, including envelope rules, endpoint groups, and streaming semantics.
