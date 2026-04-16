# Error Codes

## Purpose

Define a stable, cross-layer error taxonomy used by backend services, browser runtime, event logs, and UI surfaces.

## Status

- Current status: `Approved (Milestone 1 + M2.1 discovery-intent extension)`
- Primary drafting owners: backend/data agent and browser automation builder agent
- Review partners: frontend agent and infra/QA agent
- Reconciliation owner: planner/reviewer agent

## Scope

This document is normative for:

- stable family prefixes and code names
- retryability expectations
- API HTTP status mapping guidance
- runtime/event usage expectations

This document is informative for:

- localized end-user message text
- UI rendering style and wording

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

- Each code maps to exactly one primary failure category.
- Codes are implementation-agnostic where practical.
- API may map multiple codes to one HTTP status; code granularity must stay specific.
- Runtime and event logs SHOULD include both `error_code` and contextual details.
- User-visible messages are derived from code plus context and may vary by surface.
- New codes MUST be additive; renames are breaking changes.

## Family Prefixes

- `AUTH_*`: login/session/authentication failures against portals
- `CAPTCHA_*`: challenge detection/solving failures
- `NAVIGATION_*`: browser navigation and page-transition failures
- `VALIDATION_*`: contract, request, or user-input validation failures
- `LLM_*`: reasoning/structured-output failures
- `SYSTEM_*`: infrastructure, unexpected runtime, and internal failures
- `CONFIG_*`: local config loading and validation failures
- `DISCOVERY_*`: job ingestion and ranking pipeline failures (including intent validation and external search/crawl resolution)
- `ARTIFACT_*`: file/blob/artifact persistence and retrieval failures
- `RATE_LIMIT_*`: pacing/cooldown/concurrency gate failures
- `RUN_*`: application run lifecycle and transition failures
- `PROFILE_*`: profile and preference resource failures
- `RESUME_*`: resume and resume-version resource failures
- `ANSWER_*`: answer bank resource failures
- `JOB_*`: job resource and queueing failures
- `STREAM_*`: event stream transport failures

## Canonical Error Codes (M1)

### Validation and request errors

| Code | Meaning | Retryable | API Status |
| --- | --- | --- | --- |
| `VALIDATION_REQUIRED_FIELD_MISSING` | Required field absent in request/config payload | no | 422 |
| `VALIDATION_INVALID_FORMAT` | Field format invalid (email, URL, phone, etc.) | no | 422 |
| `VALIDATION_INVALID_ENUM` | Value not in allowed enum set | no | 422 |
| `VALIDATION_INVALID_RANGE` | Numeric or date range outside allowed bounds | no | 422 |
| `VALIDATION_INVALID_QUERY` | Query parameter set is invalid or contradictory | no | 400 |
| `VALIDATION_CONFLICT` | Request conflicts with current resource state | no | 409 |
| `VALIDATION_UNSUPPORTED_FILE_TYPE` | Uploaded file type is unsupported | no | 422 |
| `VALIDATION_FILE_TOO_LARGE` | Uploaded file exceeds allowed size | no | 422 |
| `VALIDATION_MAX_LENGTH_EXCEEDED` | String or payload exceeds max length | no | 422 |

### Profile and materials errors

| Code | Meaning | Retryable | API Status |
| --- | --- | --- | --- |
| `PROFILE_NOT_FOUND` | Profile resource missing | no | 404 |
| `PREFERENCE_NOT_FOUND` | Job preference resource missing | no | 404 |
| `RESUME_NOT_FOUND` | Resume not found by ID | no | 404 |
| `RESUME_VERSION_NOT_FOUND` | Resume version not found by ID | no | 404 |
| `COVER_LETTER_NOT_FOUND` | Cover letter not found by ID | no | 404 |
| `ANSWER_NOT_FOUND` | Answer-bank entry not found by ID | no | 404 |
| `ANSWER_DUPLICATE_QUESTION_KEY` | Duplicate `question_key` for profile | no | 409 |

### Discovery and job errors

| Code | Meaning | Retryable | API Status |
| --- | --- | --- | --- |
| `DISCOVERY_SOURCE_UNAVAILABLE` | One or more discovery connectors unavailable | yes | 503 |
| `DISCOVERY_NORMALIZATION_FAILED` | Raw source payload cannot be normalized | yes | 500 |
| `DISCOVERY_RUN_NOT_FOUND` | Discovery run resource missing | no | 404 |
| `DISCOVERY_INTENT_INVALID` | `intent` payload failed validation (missing required fields, contradictory limits, empty target set where forbidden) | no | 422 |
| `DISCOVERY_SEARCH_FAILED` | External search or aggregator API failed or returned unusable results | yes | 502 |
| `DISCOVERY_ROBOTS_DENIED` | Fetch blocked by robots policy or operator domain rules for this run | no | 403 |
| `DISCOVERY_TARGET_RESOLUTION_FAILED` | Could not resolve a careers URL or employer target within the run (may appear on per-target records; terminal run may use this or `SYSTEM_INTERNAL_ERROR`) | no | 500 |
| `DISCOVERY_ATS_UNRESOLVED` | Careers page reached but ATS parameters could not be extracted (per-target/board; non-fatal for other targets) | no | 500 |
| `JOB_NOT_FOUND` | Job resource missing | no | 404 |
| `APPLICATION_NOT_FOUND` | Application resource missing | no | 404 |
| `APPLICATION_ALREADY_EXISTS` | Application already exists for job/profile pair | no | 409 |

### Run lifecycle errors

| Code | Meaning | Retryable | API Status |
| --- | --- | --- | --- |
| `RUN_NOT_FOUND` | Run resource missing | no | 404 |
| `RUN_INVALID_START_STATE` | Start requested from invalid upstream state | no | 409 |
| `RUN_TRANSITION_FORBIDDEN` | Requested state transition is not allowed | no | 409 |
| `MANUAL_TASK_NOT_FOUND` | Manual task resource missing | no | 404 |
| `MANUAL_TASKS_UNRESOLVED` | Resume blocked by open manual tasks | no | 409 |
| `RUN_CHECKPOINT_MISSING` | Required checkpoint state is unavailable | yes | 500 |

### Auth, captcha, and navigation errors

| Code | Meaning | Retryable | API Status |
| --- | --- | --- | --- |
| `AUTH_INVALID_CREDENTIALS` | Portal login credentials invalid | no | 401 |
| `AUTH_MFA_REQUIRED` | MFA challenge requires operator action | no | 409 |
| `AUTH_SESSION_EXPIRED` | Portal session expired and reauth required | yes | 401 |
| `CAPTCHA_DETECTED` | CAPTCHA challenge detected | no | 409 |
| `CAPTCHA_UNSUPPORTED_TYPE` | Unsupported CAPTCHA type encountered | no | 409 |
| `CAPTCHA_SOLVER_FAILED` | Automated CAPTCHA solve failed | yes | 500 |
| `NAVIGATION_TIMEOUT` | Browser navigation timed out | yes | 504 |
| `NAVIGATION_TARGET_NOT_FOUND` | Expected element/target missing | yes | 409 |
| `NAVIGATION_STALE_PAGE_CONTEXT` | Page changed before action could execute | yes | 409 |

### LLM, config, artifacts, and system errors

| Code | Meaning | Retryable | API Status |
| --- | --- | --- | --- |
| `LLM_OUTPUT_SCHEMA_INVALID` | LLM output fails contract validation | yes | 500 |
| `LLM_LOW_CONFIDENCE` | LLM confidence below allowed threshold | no | 409 |
| `CONFIG_FILE_MISSING` | Required local config file is missing | no | 500 |
| `CONFIG_PARSE_ERROR` | Config file parse/deserialize failure | no | 500 |
| `CONFIG_REQUIRED_KEY_MISSING` | Required config key missing | no | 500 |
| `CONFIG_INVALID_VALUE` | Config key value fails validation rules | no | 500 |
| `CONFIG_SECRET_IN_TEMPLATE` | Secret detected in `.example.toml` file | no | 500 |
| `ARTIFACT_UPLOAD_FAILED` | Artifact write or upload failed | yes | 500 |
| `ARTIFACT_NOT_FOUND` | Artifact ID cannot be resolved | no | 404 |
| `ARTIFACT_ACCESS_DENIED` | Artifact exists but is not accessible | no | 403 |
| `STREAM_UNAVAILABLE` | Stream backend not available | yes | 503 |
| `RATE_LIMIT_DISCOVERY_COOLDOWN` | Discovery rejected due to cooldown policy | yes | 429 |
| `RATE_LIMIT_DOMAIN_THROTTLED` | Domain-level pacing limit reached | yes | 429 |
| `SYSTEM_INTERNAL_ERROR` | Unhandled internal error fallback | yes | 500 |

## Runtime State and Transition Mapping (M1)

| Runtime condition | Required / preferred code |
| --- | --- |
| invalid transition request from API or runtime | `RUN_TRANSITION_FORBIDDEN` |
| start requested from non-startable state | `RUN_INVALID_START_STATE` |
| resume requested while manual tasks unresolved | `MANUAL_TASKS_UNRESOLVED` |
| resume requested without valid checkpoint | `RUN_CHECKPOINT_MISSING` |
| pause due to low confidence | `LLM_LOW_CONFIDENCE` |
| pause due to MFA/manual auth | `AUTH_MFA_REQUIRED` |
| pause due to CAPTCHA detection | `CAPTCHA_DETECTED` or `CAPTCHA_UNSUPPORTED_TYPE` |
| terminal run failure after unrecoverable runtime error | underlying domain code or `SYSTEM_INTERNAL_ERROR` |

## Event Usage Rules

- Event payloads with `severity=error` MUST include one code from this document.
- `state_transitioned` events MAY include `error_code` when transition is into `paused` or `failed`.
- `run_failed` events MUST include one canonical code and failure summary context.

## Reserved Prefixes and Extension Policy

- Prefixes in this document are reserved for shared cross-layer use.
- Portal-specific subcodes are allowed in later milestones only if they preserve the top-level family prefix and do not replace canonical generic codes.
- Deprecated codes SHOULD remain parseable and map to a current canonical replacement during migration windows.

## Producer Guidance

- API handlers MUST return one canonical code from this document.
- Runtime events SHOULD include `error_code` whenever an action fails or pauses due to error.
- State transition failures SHOULD use `RUN_*` family.
- Config loading failures SHOULD stop startup before processing user requests.

## Unmapped framework and routing errors (informative)

- FastAPI/Starlette may raise `HTTPException` or return a framework-level **404** for unmatched routes before application handlers run.
- The global exception handler may map these to the standard API error envelope with **`SYSTEM_INTERNAL_ERROR`** while **preserving the HTTP status** (e.g. 404). Clients SHOULD treat **HTTP status** as authoritative for “not found” / routing when the envelope uses this generic system code.
- This taxonomy does **not** define a dedicated canonical leaf code for generic framework 404s; adding one (for example `SYSTEM_ROUTE_NOT_FOUND`) would be a **contract revision** if UI or clients need a distinguishable code.

## Retryability Semantics

- `Retryable = yes`: caller MAY retry automatically with backoff if idempotent.
- `Retryable = no`: caller SHOULD require user/input/state correction before retry.
- Retryability is advisory; runtime domain policies can still block retries.

## Open Questions

- Should portal-specific subcodes (e.g. `AUTH_WORKDAY_*`) be introduced in M2 while preserving top-level generic codes?
- Should HTTP mapping for config failures move to `422` for user-fixable local files in a dedicated setup endpoint?
- Should `SYSTEM_INTERNAL_ERROR` responses include opaque correlation IDs only, or also sanitized diagnostic hints?

## Change Log

- **M4:** Documented informative behavior for unmapped `HTTPException` / framework 404s mapped to `SYSTEM_INTERNAL_ERROR` with status preserved.
- Milestone 1 structure seeded by planner/reviewer agent.
- Milestone 1 baseline taxonomy completed with family prefixes, canonical leaf codes, retryability, and API mapping guidance.
- Final planner/reviewer reconciliation added discovery/application/manual-task resource error coverage required by the approved API contracts.
- **M2.1:** Added intent-driven discovery errors (`DISCOVERY_INTENT_INVALID`, `DISCOVERY_SEARCH_FAILED`, `DISCOVERY_ROBOTS_DENIED`, `DISCOVERY_TARGET_RESOLUTION_FAILED`, `DISCOVERY_ATS_UNRESOLVED`).
