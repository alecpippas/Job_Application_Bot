# Milestone 4: Local Frontend and Operator UX

## Purpose

Deliver the **local React + TypeScript operator console** so a single user can configure the system, inspect discovery results, manage the application queue, watch **live run logs and artifacts**, and **resume paused runs**—using only **published API contracts** and the wire shapes mirrored in `backend/contracts/` (for example `ApplicationRunResource`, `RunEventProjection`), without depending on private backend or runtime internals.

## Status

- Current status: `Not started` (ready for implementation kickoff)
- Milestone owner: planner/reviewer agent
- Execution lead: frontend agent

## Primary Owners

- **frontend agent** — `frontend/` (Vite + React + TypeScript per master plan)

## Supporting Roles

- **backend/data agent** — CORS, auth-less local dev headers, or small API adjustments if the UI uncovers a **contract gap** (with planner approval)
- **planner/reviewer agent** — contract doc updates in `docs/contracts/` when API semantics are clarified for the UI
- **infra/QA agent** — frontend build in CI, smoke scripts, e2e against local API if owned under `infra/` / `tests/`

## Depends On

- [Milestone 0](MILESTONE_0.md), [Milestone 1](MILESTONE_1.md), [Milestone 2](MILESTONE_2.md), [Milestone 2.1](MILESTONE_2_1.md)
- [Milestone 3](MILESTONE_3.md) — **approved baseline** (runtime worker, run/event projections, manual tasks)
- `docs/ownership/FILE_OWNERSHIP.md`
- `.cursor/plans/job-bot-architecture_f4c9bbe7.plan.md` (Milestone 4 scope)

## Authoritative Documents

| Document | Role in M4 |
| --- | --- |
| [API_CONTRACTS.md](../contracts/api/API_CONTRACTS.md) | All HTTP resources, pagination, run control, manual tasks, events, artifacts |
| [EVENT_SCHEMAS.md](../contracts/events/EVENT_SCHEMAS.md) | Event projection fields for log/timeline UI; SSE `run_event` shape |
| [APPLICATION_STATE_MACHINE.md](../contracts/runtime/APPLICATION_STATE_MACHINE.md) | Run status display, legal transitions, pause reasons |
| [ERROR_CODES.md](../contracts/errors/ERROR_CODES.md) | User-visible error mapping |
| [LOCAL_CONFIG_FORMATS.md](../contracts/config/LOCAL_CONFIG_FORMATS.md) | Operator guidance for local config paths (UI may link to docs, not read secrets) |
| [CONVENTIONS.md](../contracts/CONVENTIONS.md) | Naming and envelope rules |

**Python mirrors (informative for types/codegen):** `backend/contracts/projections.py`, `backend/contracts/run_control.py` — align generated or hand-written TS types with these shapes.

## Implementation Targets

- `frontend/` — React app: profile, resumes, answer bank, preferences, jobs, applications, runs, manual tasks, artifact links
- Do **not** own `backend/*` except any agreed generated client output location

## Deliverables

### Core screens (per master plan)

- Profile and eligibility fields; job preferences
- Resume library and version selection
- Answer bank and reusable long-form answers
- Discovered jobs list with ranking summary; queue actions
- **Applications / runs** — statuses `queued`, `running`, `paused`, `submitted`, `failed`, `cancelled`; detail view with timeline
- **Live execution** — `GET /api/application-runs/{run_id}/events/stream` (SSE) and/or polling replay; link to `GET /api/artifacts/{id}` / download URL pattern

### Operator flows

- Start run (`POST /api/application-runs/start`), pause (`.../pause`), resume (`.../resume`), cancel (`.../cancel`) with **documented semantics**:
  - **Resume (M3 deviation):** API returns `status: queued` after resume so the worker can re-claim; UI should treat “resumed” as **queued → running** in sequence, not as an error (see [MILESTONE_3.md](MILESTONE_3.md) closeout).
- Manual tasks: list, detail, resolve — surface `pause_reason` and blocking copy from run payload/events where available
- Edit-and-resume UX for missing data, CAPTCHA, auth — **review-first**; no silent auto-submit of secrets

### Technical

- TanStack Query (or equivalent) for server state; stable `request_id` / error envelope handling per `API_CONTRACTS.md`
- Local dev: document `npm run dev` + API base URL (e.g. proxy to `http://127.0.0.1:8000`)

## Out of Scope

- Outreach, recruiter enrichment, adaptive learning (Milestone 6 — master plan)
- Full observability / replay product (Milestone 5 — master plan)
- Multi-user auth, hosted deployment
- Rewriting `docs/contracts/*.md` without planner/reviewer

## Acceptance Criteria

- A local operator can complete **profile → materials → discovery/queue → start run → observe live events** without using SQL or ad hoc scripts.
- UI reflects **current** `ApplicationRun.status` and manual task state from the API.
- Paused runs can be **resumed** through the UI when manual tasks are resolved per API rules (`MANUAL_TASKS_UNRESOLVED` when blocked).
- Frontend imports/API usage map to **published** routes and fields in `API_CONTRACTS.md`; no reliance on undocumented internal modules.
- Basic responsiveness and readable layout for long event streams (virtualization or pagination acceptable).

## Handoff From Milestone 3

- Stable resources: `ApplicationRun` JSON via `application_run_to_resource` shape; event replay/SSE via `run_event_to_projection`.
- Known **M3 deviations** to respect in UX copy and state logic: resume → `queued`; API pause may omit `run_paused` event (see M3 closeout).

## Handoff To Milestone 5

- Operator workflows exercised in production-like local use; list of desired **logs, retries, and recovery** improvements for QA hardening.

## Ownership and Dependency Notes

| Topic | Owner |
| --- | --- |
| `frontend/` | frontend agent |
| `backend/api/` changes | backend/data + planner if contract-affecting |
| `docs/contracts/*.md` | planner/reviewer |

## Related Milestones

- Previous: [Milestone 3](MILESTONE_3.md)
- Next: Milestone 5 — see [.cursor/plans/job-bot-architecture_f4c9bbe7.plan.md](../../.cursor/plans/job-bot-architecture_f4c9bbe7.plan.md)

## Change Log

- Drafted at M3 closeout for frontend kickoff.
