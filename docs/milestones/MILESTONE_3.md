# Milestone 3: Browser Automation Runtime

## Purpose

Deliver the **resumable application execution loop** end to end: a Python run coordinator plus Playwright-based **observe → plan → act → verify → checkpoint** cycles that persist state, emit contract-shaped events, honor the **application state machine**, and pause safely for CAPTCHA, auth, low confidence, and recovery failures—without building the React operator UI (Milestone 4) or full observability hardening (Milestone 5).

## Status

- Current status: `Approved with documented deviations (M3 closeout)`
- Milestone owner: planner/reviewer agent
- Execution lead: browser automation builder agent

## Primary Owners

- **browser automation builder agent** — `backend/runtime/`, `backend/browser/`, domain/site overrides under those trees

## Supporting Roles

- **backend/data agent** — Alembic/schema changes under `backend/db/`, new or adjusted FastAPI routes under `backend/api/`, and shared Pydantic models under `backend/contracts/` when runtime needs cannot stay local to `backend/runtime/`
- **infra/QA agent** — Playwright/browser dependencies in CI or `infra/`, contract-oriented or smoke tests under `tests/` and `infra/` that exercise public APIs and runtime boundaries
- **planner/reviewer agent** — contract drift review, milestone acceptance, coordinated updates to `docs/contracts/` when implementation proves a doc gap

## Depends On

- [Milestone 0](MILESTONE_0.md), [Milestone 1](MILESTONE_1.md), [Milestone 2](MILESTONE_2.md) (approved baselines)
- [Milestone 2.1](MILESTONE_2_1.md) — discovery intent model is orthogonal; runtime consumes **jobs and apply URLs** produced under M2/M2.1, not discovery configuration mechanics
- `docs/ownership/FILE_OWNERSHIP.md`
- `.cursor/plans/job-bot-architecture_f4c9bbe7.plan.md` (Milestone 3 scope in master plan)

## Authoritative Documents

Treat these as normative for Milestone 3 unless an explicit contract-update task or planner approval says otherwise:


| Document                                                                          | Role in M3                                                                                                             |
| --------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------- |
| [CONVENTIONS.md](../contracts/CONVENTIONS.md)                                     | Naming, precedence, change control                                                                                     |
| [RUNTIME_CONTRACTS.md](../contracts/runtime/RUNTIME_CONTRACTS.md)                 | `ObservedPage`, `FormField`, actions, `ApplicationRun`, failures, CAPTCHA, portal session shapes                         |
| [APPLICATION_STATE_MACHINE.md](../contracts/runtime/APPLICATION_STATE_MACHINE.md) | Legal `RunStatus` transitions, pause reasons, terminal rules                                                           |
| [EVENT_SCHEMAS.md](../contracts/events/EVENT_SCHEMAS.md)                          | Envelopes, event families (`page_observed`, `action_*`, `llm_decision_made`, `run_paused`, `state_transitioned`, etc.)   |
| [ERROR_CODES.md](../contracts/errors/ERROR_CODES.md)                              | `RUN_*`, `CAPTCHA_*`, `AUTH_*`, and other codes surfaced on failures and pauses                                        |
| [API_CONTRACTS.md](../contracts/api/API_CONTRACTS.md)                             | Run control, manual tasks, events replay, SSE stream, artifacts (including download pattern noted in M2 closeout)      |
| [LOCAL_CONFIG_FORMATS.md](../contracts/config/LOCAL_CONFIG_FORMATS.md)            | Portal credentials, session storage expectations; **not** discovery board configuration                                |
| [DB_SCHEMA_STUBS.md](../contracts/db/DB_SCHEMA_STUBS.md)                          | `application_runs`, `application_steps`, `manual_tasks`, `run_events`, artifacts linkage                               |


Informative cross-reads:

- [DISCOVERY_INTENT_AND_RESOLUTION.md](../architecture/DISCOVERY_INTENT_AND_RESOLUTION.md) — how apply URLs and job records reach the queue (no M3 reimplementation of discovery)

## Implementation Targets (Owned Directories)

Primary code:

- `backend/runtime/` — run coordinator, state machine driver, planner/merger, checkpoint orchestration, recovery hooks, integration with persistence and OpenAI client
- `backend/browser/` — Playwright driver, observer, action executor, upload helpers, CAPTCHA detection hooks, optional site override modules

Coordination surfaces (not owned by browser agent for arbitrary rewrites):

- `backend/api/` — use existing run lifecycle endpoints; new control-plane routes require **backend/data** ownership or a joint, planner-tracked change
- `backend/db/` — migrations and repository extensions require **backend/data** ownership when schema or shared repos change
- `backend/contracts/` (Python) — owned by **backend/data**; runtime-specific models may live under `backend/runtime/` unless explicitly shared
- `backend/core/` — reuse settings, OpenAI wrapper, IDs, logging; substantive new cross-cutting behavior should be agreed with backend/data if it affects multiple agents

## Deliverables

### Run coordinator and state machine

- A **single coherent worker path** that picks up runs in `queued`, transitions to `running`, and drives execution until `submitted`, `failed`, `cancelled`, or `paused` per [APPLICATION_STATE_MACHINE.md](../contracts/runtime/APPLICATION_STATE_MACHINE.md).
- **Pause/resume/cancel** behavior aligned with existing API semantics (`POST` start/pause/resume/cancel) and persisted rows in `application_runs`.
- **Process restart resilience**: after crash or stop, a resumed run continues from the **latest persisted checkpoint** and DB state, not from a full replay of all historical actions (align with [RUNTIME_CONTRACTS.md](../contracts/runtime/RUNTIME_CONTRACTS.md) checkpoint invariants).

### Playwright browser layer

- **Observer** producing `ObservedPage` (and nested `FormField` / action target summaries) per [RUNTIME_CONTRACTS.md](../contracts/runtime/RUNTIME_CONTRACTS.md), with heavy DOM and screenshots stored as **artifacts** referenced by ID.
- **Executor** performing **one validated action at a time** for allowed `ActionType` values; reject or skip targets that do not match the current observed page.
- **Verifier** for sensitive steps (e.g. submit): confirm postconditions before marking `submitted`.
- **Navigation** to the job’s apply URL from run/application context (data loaded via existing repos or API-internal services).

### Planning: deterministic + LLM

- Deterministic field mapping from profile snapshot, answer bank, and resume selection into observed fields **first**.
- Structured OpenAI calls for **ambiguous** fields, branching, and long-form answers; **merge** LLM output with deterministic plan per contract intent.
- **Low-confidence path**: pause with `pause_reason=low_confidence` and sufficient payload for a future operator (M4); do not silently guess past agreed thresholds (see master plan pseudocode ~0.65 as a starting point; codify in runtime config/constants).

### CAPTCHA and auth

- **CAPTCHA detection** (DOM/signatures/iframes) → capture evidence artifacts → OpenAI vision **only** where contract allows automated resolution; otherwise `pause_reason=captcha` and optional `manual_task` linkage per [EVENT_SCHEMAS.md](../contracts/events/EVENT_SCHEMAS.md).
- **Login/session**: load credentials from `config/portal_accounts.local.toml` per [LOCAL_CONFIG_FORMATS.md](../contracts/config/LOCAL_CONFIG_FORMATS.md); persist/reuse session state under agreed local paths; handle `manual_auth` pause when automation cannot proceed.
- Update `portal_accounts_meta` / session fields where the contract expects runtime-maintained session status.

### Events, steps, artifacts

- Append **contract-shaped** rows to `run_events` for the families the runtime produces (at minimum: `page_observed`, action results, `state_transitioned`, `run_paused`, `llm_decision_made` when used, submission/failure events as applicable).
- Record `application_steps` for executed actions with outcomes aligned to `StepOutcome`.
- Create artifact records and on-disk blobs for screenshots, traces, DOM snapshots, uploads, and CAPTCHA crops as required by [RUNTIME_CONTRACTS.md](../contracts/runtime/RUNTIME_CONTRACTS.md) and [DB_SCHEMA_STUBS.md](../contracts/db/DB_SCHEMA_STUBS.md).

### Site overrides

- **Extension mechanism** keyed by **hostname** and **page/template fingerprint** for selector hints, wait rules, or special-case flows—without forking the core loop per site.

### Integration with Milestone 2 control plane

- **SSE / replay**: extend the existing `GET /api/application-runs/{run_id}/events/stream` behavior so **live** execution events appear during runs (M2 delivered replay + heartbeat; M3 attaches the producer). Preserve the **route shape and envelope** unless a planner-approved contract revision changes it.
- Wire worker startup to the deployed app: e.g. FastAPI lifespan task, background worker process, or documented **local dev** entrypoint in `backend/README.md` / `infra/README.md` (choose one approach and document it).

## Out of Scope

- React operator dashboard and human-in-the-loop **UI** (Milestone 4 / frontend milestone); M3 still creates `manual_tasks` and pauses with enough context for a future UI.
- Full **replay tooling**, distributed tracing product, retention policies, and anti-fragility **rate-limit matrices** as a deliverable (Milestone 5); M3 may emit basic `rate_limited` pauses if trivially detected.
- Outreach, adaptive learning, broad new ATS coverage (Milestone 6).
- Unilateral rewrites of shared contract markdown or `backend/api`/`backend/db` without ownership rules above.
- Production deployment, multi-tenant security hardening beyond local-first assumptions.

## Acceptance Criteria

- A run in `queued` can be driven to **at least one** successful path on a **contract-agreed reference fixture or documented test portal** (e.g. static HTML fixture or stable demo apply flow): observe → act → checkpoint persisted → event rows visible via `GET /api/application-runs/{run_id}/events` and/or SSE.
- **State transitions** match [APPLICATION_STATE_MACHINE.md](../contracts/runtime/APPLICATION_STATE_MACHINE.md); illegal transitions are impossible from normal operation (assertable in tests or documented guards).
- **Pause** paths demonstrable for: `captcha` (or unsupported CAPTCHA), `low_confidence`, and `manual_auth` **or** `recovery_failed` (minimum two distinct pause reasons exercised in tests or scripted demo).
- **Resume** after pause and after **process restart** continues from last checkpoint without duplicating terminal submission.
- **Submitted** is only reached when verifier confirms submission postcondition per state machine doc (not merely “submit clicked”).
- **Cancel** from `queued` or `running` leaves the run in `cancelled` with consistent events.
- **Secrets**: no passwords or raw session secrets in event payloads or operator-visible logs by default (align with [RUNTIME_CONTRACTS.md](../contracts/runtime/RUNTIME_CONTRACTS.md) and [LOCAL_CONFIG_FORMATS.md](../contracts/config/LOCAL_CONFIG_FORMATS.md)).
- **Error codes** on failure/pause paths use families defined in [ERROR_CODES.md](../contracts/errors/ERROR_CODES.md) where applicable.
- **Ownership respected**: changes under `backend/runtime/` and `backend/browser/` are primary; cross-directory changes are reviewed for `FILE_OWNERSHIP.md` compliance.

## Handoff From Milestone 2

Consume without redesigning:

- `application_runs`, `application_steps`, `manual_tasks`, `run_events`, artifact tables and repositories as implemented.
- Run control and events API routes as implemented; **opaque cursor** replay semantics from M2 closeout remain acceptable unless M3 introduces concurrent event writers and forces keyset cursors (then reconcile with planner).
- Postgres-only event store (no MongoDB requirement).

## Handoff To Milestone 4

- Stable **run and event projections** for the frontend: `ApplicationRun` resource shape, pause reasons, manual task listings, artifact references for timeline UI.
- Documented **operator resume** contract: which API calls and payload fields unlock `paused → running` for each pause reason.

## Ownership and Dependency Notes


| Topic                       | Constraint                                                                                                       |
| --------------------------- | ---------------------------------------------------------------------------------------------------------------- |
| `backend/db/` migrations    | **backend/data agent** (or planner-coordinated PR)                                                               |
| New FastAPI routes          | **backend/data agent** unless only internal imports from runtime into existing services                          |
| `docs/contracts/*.md`       | **planner/reviewer** or explicit contract-update milestone; runtime agent proposes diffs, does not silently norm |
| `backend/contracts/` Python | **backend/data agent**; runtime may use or mirror types locally until shared extraction is agreed                |
| `tests/` Playwright/e2e     | **infra/QA** can own; browser agent supplies hooks/fixtures as needed                                            |


**Conflicts to escalate early:** schema gaps (missing checkpoint blob columns, session storage keys), API gaps (no way to inject operator input for resume), or contract ambiguity between [RUNTIME_CONTRACTS.md](../contracts/runtime/RUNTIME_CONTRACTS.md) and [API_CONTRACTS.md](../contracts/api/API_CONTRACTS.md).

## Review checkpoint: Backend/Data cleanup (M3-B → M3-C)

**Reviewer:** planner/reviewer agent  
**Inputs:** `M3-B_to_M3-C_diff.txt`, workspace follow-up (contracts package, `backend/db/migrations/versions/20260409_m3_submission_artifact_fk.py`, `backend/runtime/event_log.py`).

### Verdict

- **Productive:** Yes. Centralizes run/event wire shapes in `backend/contracts/projections.py`, adds `StartRunRequest` in `backend/contracts/run_control.py`, wires `routes.py` to those helpers, adds a **real FK** from `application_runs.submission_artifact_id` to `artifacts.id` with `ON DELETE SET NULL` (migration present), and removes duplicate projection logic from `backend/runtime/event_log.py`.
- **Ownership (consequential):** **No material violation.** All primary edits sit in backend/data-owned trees: `backend/api/`, `backend/db/`, `backend/contracts/`. One file under `backend/runtime/` was touched **only** to delete duplicated projection code after moving the canonical mapper to `backend/contracts/` — appropriate coordination, but **not** a pattern to repeat without a short note or joint review.

### Findings (by severity)

| Severity | Finding |
|----------|---------|
| **Low** | **Runtime file touched:** `backend/runtime/event_log.py` is browser-agent-owned per `FILE_OWNERSHIP.md`. Backend/data removed `event_to_projection` here (duplicate of `run_event_to_projection`). **Outcome:** Acceptable deduplication; **future:** prefer browser agent or explicit planner acknowledgment for any non-trivial runtime edits. |
| **Low** | **Milestone doc:** Backend/data reformatted `MILESTONE_3.md` tables; **planner** owns `docs/milestones/`. That introduced typos (`pLortal`, broken `` `action_*` ``). **Outcome:** Corrected in planner review. |
| **Info** | **`POST /api/application-runs/{run_id}/pause`:** Now only when `status == "running"` (was `running` or `queued`). Aligns with [APPLICATION_STATE_MACHINE.md](../contracts/runtime/APPLICATION_STATE_MACHINE.md) — there is no `queued → paused` transition; use **cancel** for `queued`. |
| **Info** | **`POST /api/application-runs/start`:** Empty/missing `resume_version_id` is rejected via Pydantic on `StartRunRequest` (`min_length=1`) instead of a hand-built `VALIDATION_REQUIRED_FIELD_MISSING` envelope. **Follow-up:** confirm `tests/` and any client expect FastAPI’s default 422 body or align error handling if strict parity is required. |
| **Info** | **Migration:** `20260409_m3_submission_artifact_fk.py` applies the FK; `models.py` matches. |

### Outcome

Backend/data cleanup is **approved as in-scope** for the stated goal (shared models, routes, schema integrity). This checkpoint **does not** substitute full Milestone 3 acceptance (browser runtime, pauses, checkpoints, etc.).

---

## Final planner/reviewer pass: contracts vs `backend/contracts/` vs runtime *(M3 closeout)*

**Compared to:** `docs/contracts/` (runtime, state machine, events, API, errors), `backend/contracts/projections.py`, `backend/contracts/run_control.py`, and implementation under `backend/runtime/`, `backend/browser/`, `backend/api/routes.py` (run control), `backend/api/main.py` (lifespan worker).

### `backend/contracts/` vs wire contracts

| Area | Assessment |
| --- | --- |
| `ApplicationRunResource` / `application_run_to_resource` | Matches `API_CONTRACTS.md` run resource field set; tests validate via `ApplicationRunResource.model_validate` in `tests/test_api_contracts_m3.py`. |
| `RunEventProjection` / `run_event_to_projection` | Matches API replay/SSE projection field catalog (`schema_version`, `event_id`, `event_name`, `occurred_at`, `run_id`, optional `step_id`, `severity`, `producer`, optional `error_code`, `artifact_ids`, optional `application_id`/`job_id`, `payload`). |
| `StartRunRequest` | Aligns with `POST /api/application-runs/start`; missing `resume_version_id` maps to app-level `VALIDATION_INVALID_FORMAT` + `field_errors` via `RequestValidationError` handler in `main.py` (not legacy hand-built `VALIDATION_REQUIRED_FIELD_MISSING`). |

### Runtime behavior vs normative docs

| Topic | Assessment |
| --- | --- |
| State machine (`state_machine.py` + coordinator) | Legal transitions enforced for coordinator-driven changes; worker performs allowed `queued → running`. |
| `POST .../pause` | Only from `running`; matches `APPLICATION_STATE_MACHINE.md` (no `queued → paused`). |
| Verifier / `submitted` | `verify_submission` checks DOM/text/URL signals and demo fixture marker before `run_submitted` + `submitted` status — not submit-click-only. |
| Events | Runtime emits `page_observed`, `action_planned`, `action_executed`, `action_failed`, `state_transitioned`, `run_paused`, `run_submitted`, `run_failed`, `manual_task_created`, `captcha_detected`, `auth_challenge_detected`, etc., consistent with `EVENT_SCHEMAS.md` families. |
| Pause reasons | `captcha`, `low_confidence`, `manual_auth`, `recovery_failed`, `user_requested` (API pause) implemented in code paths. |
| Checkpoints | JSON checkpoints persisted as artifacts; `load_latest_checkpoint` restores state across worker cycles. |
| Reference fixture | `backend/runtime/fixtures/demo_apply.html` + `file://` URL documented in `backend/README.md`. |
| Worker | Daemon thread started from FastAPI lifespan (`main.py`); claims `queued` runs with `SKIP LOCKED`. |

---

## Reconciliation Outcomes at Closeout

- **Verdict:** **`Accepted with documented deviations`** — core M3 deliverables (observe → plan → act → verify → checkpoint, Playwright worker, contract-shaped events, shared Python projections) are in place and reviewed; listed deltas should be fixed or formally reconciled in docs/API in a follow-up (prefer early in M4/M5).

- **Evidence reviewed:**
  - Code: `backend/runtime/coordinator.py`, `worker.py`, `state_machine.py`, `planner.py`, `checkpoint.py`, `backend/browser/*`, `backend/api/main.py`, run routes in `backend/api/routes.py`
  - Shared types: `backend/contracts/projections.py`, `backend/contracts/run_control.py`
  - Tests: `tests/test_api_contracts_m3.py`, `tests/conftest.py` (worker stub default)
  - Infra/CI: `infra/smoke_m3_playwright.py`, `infra/PLAYWRIGHT_CI.md`, `.github/workflows/ci.yml` (Postgres service, migrations, pytest, Playwright install + CLI smoke)
  - Docs: `backend/README.md` (worker + demo fixture)

- **Contract vs implementation deltas (deviations / follow-ups):**

| ID | Severity | Topic | Notes |
| --- | --- | --- | --- |
| D1 | **Medium** | Resume transition | `POST /api/application-runs/{id}/resume` sets `status=queued`. **Forbidden** as `paused → queued` in [APPLICATION_STATE_MACHINE.md](../contracts/runtime/APPLICATION_STATE_MACHINE.md), which requires `paused → running`. **Rationale:** worker only claims `queued`; behavior is intentional for re-queue. **Follow-up:** align API to return `running` after synchronous handoff, or **amend contract** with planner approval; M4 UI must treat post-resume `queued` as normal (see [MILESTONE_4.md](MILESTONE_4.md)). |
| D2 | **Low** | API pause events | Operator `POST .../pause` records `state_transitioned` with minimal payload (`to: paused`); does **not** emit `run_paused` with full pause payload per state machine “event expectations.” Runtime-initiated pauses **do** emit `run_paused`. |
| D3 | **Low** | API vs runtime `state_transitioned` shape | Route handlers use compact payloads (`to`, `note`); coordinator uses `from_state` / `to_state` / `trigger` / `owner`. Consumers should not assume one payload shape for all `state_transitioned` rows. |
| D4 | **Info** | E2E in default pytest | Worker is **stubbed** in `tests/conftest.py` unless `JOB_BOT_ENABLE_RUNTIME_WORKER_IN_TESTS=1`; default CI does **not** run full `demo_apply.html` submit loop. **Mitigation:** documented manual path + `infra/smoke_m3_playwright.py` + optional env for integration runs. |
| D5 | **Info** | `GET /api/artifacts/{id}/download` | Still optional in `API_CONTRACTS.md` (M2 closeout); implementation exists. |
| D6 | **Info** | `llm_decision_made` | Emitted when LLM path used; not required for deterministic-only demo fixture runs. |

- **Follow-ups for M4/M5:** Resume API vs state machine (D1); optional unified `state_transitioned` / `run_paused` for API paths (D2–D3); optional pytest integration job with real worker + `file://` fixture (D4); contract line for artifact download (D5); keyset event cursors (M2 deferred).

---

## Acceptance criteria evaluation *(M3 closeout)*

| Criterion | Result | Notes |
| --- | --- | --- |
| Queued run → success on reference fixture | **Pass (documented)** | `demo_apply.html` + `file://` + verifier; path documented in `backend/README.md`. Default pytest does not assert full loop (D4). |
| State transitions match state machine | **Pass with deviation** | Coordinator + worker transitions align; **resume → `queued`** violates written matrix (D1). |
| Pause paths (≥ two reasons) | **Pass (by implementation)** | `captcha`, `low_confidence`, `manual_auth`, `recovery_failed` in code; not all paths have dedicated automated tests. |
| Resume + process restart from checkpoint | **Partial** | Checkpoint load/save implemented; **no** dedicated automated test for restart in repo; manual verification recommended. |
| `submitted` only after verifier | **Pass** | `verify_submission` gate in coordinator. |
| Cancel from `queued` or `running` | **Pass** | Covered in `test_cancel_queued_run_200`. |
| Secrets not in events/logs by default | **Pass (review)** | Payloads use artifact ids and profile fields from DB; no portal password wiring in observed page events. |
| Error codes from taxonomy | **Pass (spot-check)** | Uses `RUN_*`, `CAPTCHA_*`, `AUTH_*`, `LLM_*`, `SYSTEM_INTERNAL_ERROR`, etc.; API tests assert envelope codes. |
| Ownership | **Pass** | Per M3-B→C review; runtime/browser primary; coordinated `backend/contracts` and API. |

## Risks and Open Questions

- **Headless vs headed** Playwright and CI flakiness — document supported modes and skip rules for CI.
- **Third-party sites** — prefer fixtures and narrowly scoped integration tests; avoid coupling acceptance to live corporate apply pages without opt-in secrets and legal clarity.
- **LLM cost and latency** — configurable model selection via existing `backend/core` settings patterns.
- M2 closeout: optional documentation of `GET /api/artifacts/{id}/download` in [API_CONTRACTS.md](../contracts/api/API_CONTRACTS.md) — can be closed in M3 or a one-line contract patch.

## Related Milestones

- Previous: [Milestone 2](MILESTONE_2.md) · [Milestone 2.1](MILESTONE_2_1.md)
- Next: [Milestone 4: Local frontend and operator UX](MILESTONE_4.md) · [Milestone 5](MILESTONE_5.md)

## Change Log

- Placeholder created during Milestone 2 closeout.
- Finalized for implementation kickoff: purpose, owners, authoritative docs, deliverables, out of scope, acceptance criteria, handoffs, ownership constraints, closeout template.
- Planner review: Backend/Data cleanup checkpoint (M3-B → M3-C); fixed typos in authoritative-doc table introduced during that pass.
- **M3 closeout:** final contract/`backend/contracts`/runtime review, reconciliation table, acceptance evaluation, status set to approved with documented deviations; next milestone doc added.
