# API Contracts

## Purpose

Define the public local API surface between the Python backend and the local operator UI, as well as any internal clients that should follow the same transport contracts.

## Status

- Current status: `Approved (Milestone 1 reconciled baseline)`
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

### Validation error details (`422`)

When `error.code` is a `VALIDATION_*` code and the response status is `422`, `error.details` SHOULD use:

```json
{
  "field_errors": [
    {
      "field_path": "resume_version_id",
      "code": "required",
      "message": "resume_version_id is required",
      "constraint": "non_empty"
    }
  ],
  "invalid_fields": ["resume_version_id"]
}
```

Rules:

- `field_path` uses serialized request-body or query-field names.
- `invalid_fields` is optional but, when present, MUST only contain field names already represented in `field_errors`.
- Sensitive values MUST be redacted or omitted from `details`.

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

Portal-auth clarification:

- `401` in this local operator API refers to portal/session authentication failure against an external job site.
- `401` does NOT imply a local dashboard user-login flow in M1.

### Pagination conventions

List-style endpoints MUST return paginated `data` in this shape:

```json
{
  "data": {
    "items": [],
    "next_cursor": "opaque-cursor-or-null",
    "has_more": false
  },
  "error": null,
  "meta": {
    "request_id": "req_...",
    "timestamp": "2026-04-06T00:00:00Z"
  }
}
```

Rules:

- `items` is always present, even when empty.
- `next_cursor` is `null` when there is no next page.
- `has_more` MUST be derived from the same pagination decision as `next_cursor`.
- `cursor` request params are opaque and MUST NOT be parsed by clients.
- Unless otherwise documented, `limit` defaults are resource-specific and server-chosen.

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
- Query params: `limit`, `cursor`.
- Success `data`: paginated portal account metadata rows.
- Errors: `CONFIG_FILE_MISSING`, `CONFIG_PARSE_ERROR`, `SYSTEM_INTERNAL_ERROR`.

### Applicant Materials

#### `GET /api/resumes`

- Purpose: list resumes and current default.
- Query params: `status`, `limit`, `cursor`.
- Success `data`: paginated resumes with embedded latest version summary.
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
- Query params: `status`, `limit`, `cursor`.
- Success `data`: paginated cover letter list.

#### `POST /api/cover-letters`

- Purpose: create cover letter entry.
- Request fields: `title`, `body_markdown`, optional `target_role_hint`, `target_company_hint`.
- Success `data`: created cover letter.
- Errors: `VALIDATION_REQUIRED_FIELD_MISSING`, `VALIDATION_MAX_LENGTH_EXCEEDED`.

#### `GET /api/cover-letters/{cover_letter_id}`

- Purpose: fetch one cover letter by ID.
- Success `data`: cover letter resource.
- Errors: `COVER_LETTER_NOT_FOUND`.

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

#### `GET /api/answer-bank/{answer_id}`

- Purpose: fetch one answer-bank entry by ID.
- Success `data`: answer item resource.
- Errors: `ANSWER_NOT_FOUND`.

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

#### `GET /api/discovery-runs/{discovery_run_id}`

- Purpose: fetch discovery run progress and completion state.
- Success `data`: discovery run resource.
- Errors: `DISCOVERY_RUN_NOT_FOUND`, `SYSTEM_INTERNAL_ERROR`.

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

### Applications

#### `GET /api/applications`

- Purpose: list application queue/resources for operator views.
- Query params: `status`, `job_id`, `limit`, `cursor`, `sort`.
- Success `data`: paginated application list.
- Errors: `VALIDATION_INVALID_QUERY`.

#### `GET /api/applications/{application_id}`

- Purpose: fetch application detail and latest run summary.
- Success `data`: application resource.
- Errors: `APPLICATION_NOT_FOUND`.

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

### Manual Tasks

#### `GET /api/manual-tasks`

- Purpose: list manual tasks requiring operator action.
- Query params: `status`, `run_id`, `application_id`, `task_type`, `limit`, `cursor`.
- Success `data`: paginated manual task list.
- Errors: `VALIDATION_INVALID_QUERY`.

#### `GET /api/manual-tasks/{task_id}`

- Purpose: fetch manual task detail for operator completion.
- Success `data`: manual task resource.
- Errors: `MANUAL_TASK_NOT_FOUND`.

#### `POST /api/manual-tasks/{task_id}/resolve`

- Purpose: submit operator resolution for a blocked task.
- Request fields: `resolution_type`, optional `resolved_values`, optional `note`.
- Success `data`: updated manual task resource and affected `run_id`.
- Errors: `MANUAL_TASK_NOT_FOUND`, `VALIDATION_REQUIRED_FIELD_MISSING`, `VALIDATION_CONFLICT`.

### Logs and Streaming

#### `GET /api/application-runs/{run_id}/events/stream`

- Purpose: live SSE stream for run events.
- Transport: `text/event-stream`.
- SSE event name: `run_event`.
- SSE data payload: serialized event projection from [Event Schemas](../events/EVENT_SCHEMAS.md) with fields `schema_version`, `event_id`, `event_name`, `occurred_at`, `run_id`, optional `step_id`, `severity`, `producer`, optional `error_code`, optional `artifact_ids`, optional `application_id`, optional `job_id`, and `payload`.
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

### Replay cursor semantics

- `cursor` is an opaque replay token derived from the last returned event position.
- Clients MUST treat `cursor` as write-only.
- `since` is an exclusive lower-bound RFC3339 timestamp used for initial replay windows.
- If both `cursor` and `since` are provided, `cursor` takes precedence.

## API Resource Shapes (M1 minimum)

- `Profile`: `id`, `full_name`, `email`, `phone`, `location`, `linkedin_url`, `portfolio_url`, `work_authorization`, `requires_sponsorship`, `created_at`, `updated_at`
- `JobPreference`: `id`, `profile_id`, `preferred_titles`, `preferred_locations`, `remote_preference`, `employment_types`, `salary_min`, `salary_currency`, `include_keywords`, `exclude_keywords`, `updated_at`
- `ResumeVersionSummary`: `id`, `version_number`, `file_name`, `mime_type`, `file_size_bytes`, `created_at`
- `Resume`: `id`, `name`, `is_default`, `latest_version` (`ResumeVersionSummary`), `status`, `updated_at`
- `JobRankingSummary`: `score`, `rank`, `signals` (object with optional `title`, `semantic`, `location`, `recency`, `penalty` numeric fields), optional `explanation_ref`
- `Job`: `id`, `title`, `company_name`, `location_text`, `is_remote`, `canonical_url`, `status`, `ranking` (`JobRankingSummary`), `posted_at`, `discovered_at`
- `PortalAccountMeta`: `id`, `portal_key`, `account_label`, `login_identifier_hint`, `session_status`, `last_validated_at`, optional `session_artifact_ref`
- `DiscoveryRun`: `id`, `status`, `phase`, `source_count`, `jobs_seen`, `jobs_created`, `jobs_updated`, `error_code`, `started_at`, `finished_at`, `updated_at`
- `Application`: `id`, `job_id`, `profile_id`, `selected_resume_version_id`, `status`, `queued_at`, `submitted_at`, `last_run_id`, optional `submission_artifact_ref`, `updated_at`
- `ManualTask`: `id`, `run_id`, `application_id`, `task_type`, `reason_code`, `status`, `instructions`, optional `context_ref`, `created_at`, `resolved_at`, `updated_at`
- `ApplicationRun`: `id`, `application_id`, `job_id`, `profile_id`, `resume_version_id`, `status`, `pause_reason`, `failure_code`, `current_step_id`, `profile_snapshot_ref`, `last_checkpoint_at`, optional `portal_session_id`, optional `submission_artifact_id`, `started_at`, `ended_at`, `updated_at`

## Contract Integration Rules

- API resource `id` fields are canonical serialized resource identifiers; for run resources, `ApplicationRun.id` is the API projection of runtime `ApplicationRun.run_id` and SQL `application_runs.id`.
- `ApplicationRun.status` MUST use state names from [Application State Machine](../runtime/APPLICATION_STATE_MACHINE.md).
- Event stream and replay payloads MUST be projections of the [Event Schemas](../events/EVENT_SCHEMAS.md) envelope.
- Error codes MUST exist in [Error Codes](../errors/ERROR_CODES.md).
- API handlers MUST NOT return local file paths for secrets or credential files.

## Open Questions

- Should artifacts support byte-range streaming in M2 for large traces/videos?
- Should manual task resolution also support a typed `field_patch` contract in M2 for richer edit-and-resume workflows?

## Change Log

- Milestone 1 structure seeded by planner/reviewer agent.
- Milestone 1 baseline API contracts completed, including envelope rules, endpoint groups, and streaming semantics.
- Final planner/reviewer reconciliation aligned run/resource shapes, pagination, discovery progress, manual-task APIs, validation details, and stream projection rules.
