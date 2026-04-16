# Milestone 4: Local Frontend and Operator UX

## Purpose

Deliver the **local React + TypeScript operator console** so a single user can configure the system, run **intent-driven discovery**, inspect ranked jobs, manage the application queue, watch **live run logs and artifacts**, and **resume paused runs**—using only **published API contracts** and wire shapes mirrored in `backend/contracts/` (for example `ApplicationRunResource`, `RunEventProjection`, `StartRunRequest`), without depending on private backend or runtime internals.

## Status

- Current status: **`Accepted (M4 closeout)`**
- Milestone owner: planner/reviewer agent (this document and acceptance)
- Execution lead: **frontend agent** (implementation); **infra/QA** (CI + smoke scripts)

**Prerequisite:** [Milestone 3](MILESTONE_3.md) is **`Accepted with documented deviations`**. M3 deviation IDs **D1–D6** remain documented product/API behavior unless a later contract revision changes them.

## Primary Owners

- **frontend agent** — `frontend/` (Vite + React + TypeScript per [master plan](../../.cursor/plans/job-bot-architecture_f4c9bbe7.plan.md))

## Supporting Reviewers / Roles

- **backend/data agent** — CORS, proxy-friendly base URL, or small API fixes when the UI exposes a **contract gap** (planner approval if behavior or `docs/contracts/` changes)
- **planner/reviewer agent** — reconciles `docs/contracts/*.md` when API semantics are clarified for the UI; owns milestone acceptance
- **infra/QA agent** — frontend CI, smoke scripts, optional e2e against local API under `infra/` / `tests/` (not a substitute for M5 hardening)

## Depends On

- [Milestone 0](MILESTONE_0.md), [Milestone 1](MILESTONE_1.md), [Milestone 2](MILESTONE_2.md), [Milestone 2.1](MILESTONE_2_1.md)
- [Milestone 3](MILESTONE_3.md) — approved baseline with documented deviations (runtime worker, projections, manual tasks, SSE producer)
- [docs/ownership/FILE_OWNERSHIP.md](../ownership/FILE_OWNERSHIP.md)
- [.cursor/plans/job-bot-architecture_f4c9bbe7.plan.md](../../.cursor/plans/job-bot-architecture_f4c9bbe7.plan.md) (Milestone 4 scope in master plan)

## Authoritative Documents

| Document | Role in M4 |
| --- | --- |
| [docs/contracts/README.md](../contracts/README.md) | Contract index and change-control context |
| [API_CONTRACTS.md](../contracts/api/API_CONTRACTS.md) | All HTTP resources, pagination, envelopes, run control, manual tasks, events replay, SSE, artifact metadata |
| [EVENT_SCHEMAS.md](../contracts/events/EVENT_SCHEMAS.md) | Event projection fields for log/timeline UI; SSE `run_event` payload shape |
| [APPLICATION_STATE_MACHINE.md](../contracts/runtime/APPLICATION_STATE_MACHINE.md) | Run status display, legal transitions, pause reasons (**see M3 D1 for resume deviation**) |
| [ERROR_CODES.md](../contracts/errors/ERROR_CODES.md) | User-visible error mapping (`MANUAL_TASKS_UNRESOLVED`, discovery, validation, run errors) |
| [LOCAL_CONFIG_FORMATS.md](../contracts/config/LOCAL_CONFIG_FORMATS.md) | Operator guidance for local config paths; UI links to docs—**does not read secret files** |
| [CONVENTIONS.md](../contracts/CONVENTIONS.md) | Naming, identifiers, envelope rules |

**Informative cross-reads (do not invent fields beyond API projections):**

| Document | Role in M4 |
| --- | --- |
| [RUNTIME_CONTRACTS.md](../contracts/runtime/RUNTIME_CONTRACTS.md) | Meaning of pause payloads and artifact usage referenced from events |
| [DB_SCHEMA_STUBS.md](../contracts/db/DB_SCHEMA_STUBS.md) | Why certain foreign keys and refs appear on resources |
| [DISCOVERY_INTENT_AND_RESOLUTION.md](../architecture/DISCOVERY_INTENT_AND_RESOLUTION.md) | Product model for `POST /api/discovery-runs` intent body |

**Python mirrors (informative for types / hand-written TS):** `backend/contracts/projections.py`, `backend/contracts/run_control.py` — align client types with these shapes; **routes and JSON field names remain governed by `API_CONTRACTS.md`**.

## Implementation Targets

- `frontend/` — React app (scaffold today: [frontend/README.md](../../frontend/README.md)); all UI code and static assets
- **Do not** own `backend/*` except any **agreed** generated client output path documented in `frontend/README.md` or a short `frontend/CONTRACTS.md` note (optional; avoid duplicating normative contract text)

## Suggested Implementation Order

1. **Tooling** — Vite + React + TypeScript; API base URL / dev proxy; shared fetch wrapper for success/error envelopes and `request_id` logging; 422 handling consistent with [API_CONTRACTS.md](../contracts/api/API_CONTRACTS.md) (see M3 closeout: missing `resume_version_id` may surface as FastAPI validation).
2. **Profile and materials** — `GET/PATCH /api/profile`, `GET/PATCH /api/job-preferences`, resumes (list, upload, select-version), answer bank CRUD, cover letters as needed for queue/start flows.
3. **Discovery and jobs** — `POST /api/discovery-runs` with **intent** body (M2.1 normative), `GET /api/discovery-runs/{id}` progress, `GET /api/jobs` with filters, `POST /api/jobs/{job_id}/queue`.
4. **Applications and runs** — `GET /api/applications`, `GET /api/applications/{id}`, `GET /api/application-runs`, `GET /api/application-runs/{run_id}`, start/pause/resume/cancel per API.
5. **Live execution** — SSE `GET /api/application-runs/{run_id}/events/stream` with `Last-Event-ID` reconnect; fallback or supplement with `GET .../events` replay using opaque `cursor` + optional `since`.
6. **Artifacts** — use `GET /api/artifacts/{artifact_id}` metadata including `download_url` for timeline thumbnails and downloads; do not assume undocumented path patterns.
7. **Manual tasks** — list/detail/resolve; gate **resume** when API returns `MANUAL_TASKS_UNRESOLVED` per [ERROR_CODES.md](../errors/ERROR_CODES.md).

Parallelization: steps 2 and 3 can proceed in parallel after step 1; step 4 depends on queue existing; steps 5–7 depend on run lifecycle.

## Deliverables

### Core screens (per master plan)

- Profile and eligibility; job preferences
- Resume library and version selection for runs
- Answer bank and reusable long-form answers
- Discovery trigger + run progress; discovered jobs list with ranking summary; queue action
- **Applications / runs** — statuses per [APPLICATION_STATE_MACHINE.md](../contracts/runtime/APPLICATION_STATE_MACHINE.md): `queued`, `running`, `paused`, `submitted`, `failed`, `cancelled`; detail view with event timeline
- **Live execution** — SSE consumer and/or polling replay; artifact links from `artifact_ids` on projections

### Operator flows

- **Run control** — `POST /api/application-runs/start`, `.../pause`, `.../resume`, `.../cancel` with documented semantics
- **Resume (M3 deviation D1):** `POST .../resume` may return `status: queued` (worker re-queue). UI MUST treat **queued → running** as the normal post-resume sequence, not as failure. Copy SHOULD explain “re-queued for worker” if users see `queued` after resume.
- **Pause (M3 deviation D2):** user-initiated pause may not emit a full `run_paused` event; UI MUST rely on **GET run** and **state_transitioned** rows, not only on `run_paused`.
- **Manual tasks** — list, detail, resolve; show `pause_reason`, `failure_code`, and blocking context from run resource and events where present
- **Edit-and-resume** — review-first flows for missing data, CAPTCHA, auth; **no** silent capture or auto-submit of secrets in the UI

### Technical

- TanStack Query (or equivalent) for server state and stream-adjacent polling
- Local dev documented: `npm run dev`, API origin or proxy target (e.g. `http://127.0.0.1:8000`), CORS expectations
- Optional: OpenAPI-generated or hand-maintained TS types **derived from** contract docs, not from undocumented Python modules

## Out of Scope

- Outreach, recruiter enrichment, adaptive learning (Milestone 6 — master plan)
- Full observability / replay product, retention policies, rate-limit matrices (Milestone 5)
- Multi-user auth, hosted deployment, hardening beyond local operator assumptions
- Unilateral rewrites of `docs/contracts/*.md` or `backend/contracts/` — use planner-tracked contract updates
- Replacing Postgres event store with MongoDB (not required for M4)

## Pre-Existing Integration Risks (from M3 closeout)

Implementation agents should design the UI **defensively** against these until reconciled:

| ID | Severity | Topic | M4 implication |
| --- | --- | --- | --- |
| D1 | Medium | Resume returns `queued` vs state machine `paused → running` | UX copy and status badges; do not flag as error |
| D2 | Low | API pause may omit `run_paused` | Poll run + consume `state_transitioned` |
| D3 | Low | `state_transitioned` payload shape varies by producer | Do not parse deep payload without `event_name` / run GET |
| D4 | Info | Default pytest stubs worker | Local manual test + infra smoke for full loop |
| D5 | Info | Artifact `download` route vs doc | Prefer `download_url` from artifact metadata |
| D6 | Info | `llm_decision_made` optional | Timeline should tolerate absence |

## Acceptance Criteria

- A local operator can complete **profile → materials → discovery (intent) → jobs → queue → start run → observe live events → open artifacts** without SQL or ad hoc scripts.
- UI reflects **current** `ApplicationRun.status`, `pause_reason`, and manual task state from the API after mutations and SSE/replay updates.
- Paused runs can be **resumed** from the UI when API rules allow; when blocked, `MANUAL_TASKS_UNRESOLVED` (or equivalent) is surfaced and manual task resolution is actionable.
- All routes and fields used by the frontend appear in [API_CONTRACTS.md](../contracts/api/API_CONTRACTS.md) (or explicitly added there in a planner-approved contract patch); **no** imports from private `backend.runtime` or undocumented modules.
- Event timeline remains usable for long runs (virtualization, pagination, or “load more” on replay).
- **Ownership:** changes confined to `frontend/` except agreed generated artifacts; backend changes only via backend/data agent with planner involvement when contracts change.

### Acceptance criteria evaluation *(M4 closeout)*

| Criterion | Result | Notes |
| --- | --- | --- |
| End-to-end operator path without SQL | **Pass** | Pages cover profile, preferences, materials, intent discovery, jobs, queue, applications, runs, run detail (SSE + replay + artifacts), manual tasks (`frontend/src/pages/*`, `App.tsx` routes). |
| Live status / pause / manual tasks | **Pass** | TanStack Query + polling where needed; `RunDetailPage` handles D1/D2/D3 copy and `MANUAL_TASKS_UNRESOLVED`. |
| Contract-traceable API usage | **Pass** | All calls use `/api/...` via `api/client.ts`; `types.ts` references contract docs; no Python/runtime imports in `frontend/src`. |
| Long event streams | **Pass** | Run events use `useInfiniteQuery` paginated replay; live SSE merged by `event_id` (`RunDetailPage`, `useRunEventStream.ts`). |
| Ownership | **Pass** | Frontend under `frontend/`; backend CORS and envelopes in `backend/api/`; `docs/contracts` updated by planner where noted below. |

## Handoff From Milestone 3

- **Projections:** `application_run_to_resource`, `run_event_to_projection` in `backend/contracts/projections.py` match API listings in [API_CONTRACTS.md](../contracts/api/API_CONTRACTS.md).
- **Worker:** run worker started from app lifespan (see `backend/README.md`); UI assumes **local** backend is running for live SSE.
- **Deviations:** embed D1–D3 in run-detail and manual-task UX (see table above).

## Handoff To Milestone 5

- Document **operator pain points** from real use: log noise, missing retry affordances, recovery flows, flaky SSE, artifact size issues — feeds observability and QA hardening.
- List any **contract amendments** required (e.g. resume status code, unified `state_transitioned`) for planner batching into M5 or an early contract patch.

## Ownership and Dependency Notes

| Topic | Owner |
| --- | --- |
| `frontend/` | frontend agent |
| `backend/api/`, `backend/db/`, `backend/contracts/` Python | backend/data (+ planner if contract-affecting) |
| `docs/contracts/*.md`, `docs/milestones/*` | planner/reviewer |
| `infra/`, `tests/` CI/e2e | infra/QA |

**Escalate early:** CORS or SSE proxy issues in local dev; missing API for a screen that is clearly in master plan scope; ambiguity between [RUNTIME_CONTRACTS.md](../contracts/runtime/RUNTIME_CONTRACTS.md) and [API_CONTRACTS.md](../contracts/api/API_CONTRACTS.md).

## Reconciliation Outcomes at Closeout

**Verdict:** **`Accepted`** — operator UI, API integration, and guardrail automation meet Milestone 4 scope; remaining items are **follow-ups** for Milestone 5 or optional contract tightening, not blockers.

| Area | Verdict | Notes / evidence |
| --- | --- | --- |
| Contract vs UI usage | **Pass** | `frontend/src` routes match published API paths; `types.ts` aligns with envelope + resources from `API_CONTRACTS.md` / `EVENT_SCHEMAS.md`. |
| D1–D3 UX handling | **Pass** | `RunDetailPage.tsx`: requeued-after-resume hint (D1), polling + timeline note (D2/D3). |
| SSE + replay | **Pass** | `GET .../events` infinite replay + `EventSource` on `.../events/stream` (`useRunEventStream.ts`). Native `EventSource` reconnect uses `Last-Event-ID` when the server emits SSE `id:` fields; **no custom reconnect URL** in code—acceptable for M4; strengthen in M5 if flaky networks need it. |
| Manual tasks + resume | **Pass** | Resolve mutation + `MANUAL_TASKS_UNRESOLVED` handling on resume. |
| Ownership | **Pass** | `FILE_OWNERSHIP.md` includes `backend/discovery/` under backend/data; planner-owned contract updates applied for M4 (see below). |
| Infra / CI | **Pass** | `.github/workflows/ci.yml` job `frontend`: `npm ci` + `npm run build`; `infra/README.md` M4 section; optional `infra/smoke_m4_api.py`. |

### Contract vs implementation notes *(planner reconciliation)*

| Topic | Assessment |
| --- | --- |
| `docs/contracts/README.md`, `API_CONTRACTS.md`, `ERROR_CODES.md` | Post–M4 backend/UI pass: artifact `download_url` deployment note; informative `SYSTEM_INTERNAL_ERROR` + framework 404 behavior; index change log updated. |
| CORS | `backend/api/main.py` uses `CORSMiddleware` when `cors_allowed_origins` is set (settings); supports `VITE_API_BASE` cross-origin dev. |
| `manual-tasks/resolve` `resolution_type` | Still a **string** in `API_CONTRACTS.md` without enumerated values; UI uses a free-text default—**optional** future enum in contracts + validation. |
| M3 D1 (resume → `queued`) | Documented; UI aligned; formal state-machine amendment still deferred to M5 if desired. |

## Related Milestones

- Previous: [Milestone 3](MILESTONE_3.md)
- Next: [Milestone 5: Observability, Recovery, and QA Hardening](MILESTONE_5.md)

## Change Log

- Drafted at M3 closeout for frontend kickoff.
- Finalized for implementation: status, owners, authoritative docs, dependency order, M3 deviation table, acceptance criteria, closeout template, scope clarifications.
- Post–M4 backend pass: planner reconciled `ERROR_CODES.md` (framework 404 + `SYSTEM_INTERNAL_ERROR`), `API_CONTRACTS.md` (artifact `download_url` / reverse proxy), `FILE_OWNERSHIP.md` (`backend/discovery/` ownership).
- **M4 closeout:** `Accepted`; acceptance criteria evaluation table; reconciliation outcomes; infra/CI evidence; follow-ups noted for optional `resolution_type` enum and M5 SSE hardening.
