# Milestone 5: Observability, Recovery, and QA Hardening

## Purpose

Raise the system from “works locally with a dashboard” to **debuggable, repeatable, and resilient** operation aligned with the [master plan](../../.cursor/plans/job-bot-architecture_f4c9bbe7.plan.md) Milestone 5 scope:

- **Observability and evidence** — structured logging with correlation IDs, operator-usable event and artifact trails, and clear retention/sampling defaults (local-first; not a hosted APM product).
- **Recovery and QA** — integration and recovery tests across discovery, runtime, pause/resume, and failure classes; optional opt-in CI paths where a real worker or fixtures are required (`tests/conftest.py` patterns).
- **Anti-fragility** — rate limiting, pacing, cooldowns, and backoff/retry boundaries consistent with [ERROR_CODES.md](../contracts/errors/ERROR_CODES.md) (`RATE_LIMIT_*`, related run/discovery codes).
- **Data safety** — backup and restore for local **Postgres** and documented artifact paths (current implementation stores run events in Postgres, not MongoDB; see [infra/README.md](../../infra/README.md)).
- **Governance** — non-placeholder [`.cursor/rules`](../../.cursor/rules) content with index updates, and an actionable [skills/hooks plan](../agent-runtime/SKILLS_AND_HOOKS.md).

Out of scope for M5: Milestone 6 (outreach, adaptive learning, broader portal coverage), multi-tenant deployment, and SaaS observability stacks.

## Status

- Current status: **`Accepted (M5 closeout)`**
- Milestone owner: **planner/reviewer agent** (this document, contract reconciliation when scope touches `docs/contracts/`, acceptance)
- Execution lead: **infra/QA agent** (`infra/`, `tests/`, CI workflows, backup/restore scripts, test matrix)

**Prerequisite:** [Milestone 4](MILESTONE_4.md) is **`Accepted (M4 closeout)`**.

**Closeout verdict:** Core Milestone 5 deliverables are **implemented and contract-reconciled** (observability, pacing, backup/restore, test matrix + opt-in CI, governance docs). **Deferred follow-ups** (optional enum, deeper SSE client UX, full worker e2e in default CI) are documented under [Reconciliation outcomes at closeout](#reconciliation-outcomes-at-closeout) and do not block acceptance.

## Primary Owners

| Owner | Scope |
| --- | --- |
| **infra/QA agent** | `infra/`, `tests/`, `.github/workflows/` (see [Current repo baseline](#current-repo-baseline)); smoke scripts; backup/restore tooling; CI jobs and env-gated integration tests; QA-oriented docs under `docs/` **only when** agreed with planner |
| **planner/reviewer agent** | `docs/milestones/`, coordinated updates to `docs/contracts/`, `.cursor/plans/`; `.cursor/rules/README.md` and [SKILLS_AND_HOOKS.md](../agent-runtime/SKILLS_AND_HOOKS.md); ownership clarifications (e.g. [FILE_OWNERSHIP.md](../ownership/FILE_OWNERSHIP.md) gaps for rules/skills paths) |

## Supporting Reviewers / Roles

| Role | Scope |
| --- | --- |
| **backend/data agent** | `backend/api/`, `backend/core/`, `backend/db/`, `backend/discovery/` — health/metrics endpoints if added, rate limits, settings for pacing, persistence for policy state |
| **browser automation builder agent** | `backend/runtime/`, `backend/browser/` — instrumentation, trace retention hooks, recovery paths, worker behavior for resume/restart tests |
| **frontend agent** | `frontend/` — only if M5 explicitly adds operator diagnostics (e.g. reconnect UX); default M5 is **API + logs + contracts first** |

## Depends On

- [Milestone 0](MILESTONE_0.md) through [Milestone 4](MILESTONE_4.md) accepted baselines
- [docs/ownership/FILE_OWNERSHIP.md](../ownership/FILE_OWNERSHIP.md)
- [.cursor/plans/job-bot-architecture_f4c9bbe7.plan.md](../../.cursor/plans/job-bot-architecture_f4c9bbe7.plan.md) (Milestone 5 scope)
- Authoritative contracts listed below

## Authoritative Documents *(for this milestone)*

These are the normative sources for planning, implementation, and acceptance review. Implementation agents should treat **`docs/contracts/*.md`** and **`FILE_OWNERSHIP.md`** as binding for interfaces and edit boundaries.

| Document | Role in M5 |
| --- | --- |
| [docs/contracts/README.md](../contracts/README.md) | Contract index; status and change control |
| [CONVENTIONS.md](../contracts/CONVENTIONS.md) | Naming, precedence, doc structure |
| [API_CONTRACTS.md](../contracts/api/API_CONTRACTS.md) | Any new health/metrics/diagnostic HTTP surfaces; SSE/stream semantics; optional `resolution_type` tightening |
| [EVENT_SCHEMAS.md](../contracts/events/EVENT_SCHEMAS.md) | Event families, projections, correlation fields |
| [ERROR_CODES.md](../contracts/errors/ERROR_CODES.md) | `RATE_LIMIT_*`, `STREAM_*`, run/discovery failure taxonomy for tests and dashboards |
| [APPLICATION_STATE_MACHINE.md](../contracts/runtime/APPLICATION_STATE_MACHINE.md) | Recovery tests; **M3 D1** (`resume` → `queued`) reconciliation |
| [RUNTIME_CONTRACTS.md](../contracts/runtime/RUNTIME_CONTRACTS.md) | Checkpoints, artifacts, failure reports |
| [LOCAL_CONFIG_FORMATS.md](../contracts/config/LOCAL_CONFIG_FORMATS.md) | Redaction expectations for logs and operator-visible surfaces |
| [DB_SCHEMA_STUBS.md](../contracts/db/DB_SCHEMA_STUBS.md) | Entities touched by backup/restore and replay (e.g. `run_events`, artifacts) |

**Infra and agent-runtime (operational, co-owned with planner for governance):**

| Document | Role in M5 |
| --- | --- |
| [infra/README.md](../../infra/README.md) | Compose, migrations, smoke scripts, M4 UI build notes |
| [infra/PLAYWRIGHT_CI.md](../../infra/PLAYWRIGHT_CI.md) | Playwright install parity (local vs CI) |
| [.github/workflows/ci.yml](../../.github/workflows/ci.yml) | Current CI jobs: `frontend` (`npm ci` + `npm run build`), `test` (Postgres service, migrations, `pytest tests/`, `infra/smoke_m3_playwright.py`) |
| [.cursor/rules/README.md](../../.cursor/rules/README.md) | Rules index + [contract-and-ownership.md](../../.cursor/rules/contract-and-ownership.md) |
| [docs/agent-runtime/SKILLS_AND_HOOKS.md](../agent-runtime/SKILLS_AND_HOOKS.md) | Skills/hooks plan (M5 baseline) |

## Current repo baseline *(integration reality)*

Use this as the **starting point** for M5 work (avoid re-planning what already exists):

| Area | Baseline |
| --- | --- |
| **CI** | [`.github/workflows/ci.yml`](../../.github/workflows/ci.yml): separate **frontend** job; **test** job with Postgres 16, `alembic upgrade head`, `pytest tests/ -v`, `python infra/smoke_m3_playwright.py` |
| **Events store** | Run events persisted in **Postgres** (`run_events` per [infra/README.md](../../infra/README.md)); backup/restore scripts should target Postgres + artifact filesystem paths |
| **Default pytest** | [`tests/conftest.py`](../../tests/conftest.py) **stubs** the background worker unless `JOB_BOT_ENABLE_RUNTIME_WORKER_IN_TESTS=1` — integration tests that need a real worker must be opt-in and documented |
| **Smokes** | `infra/smoke_m2.py`, `infra/smoke_m3_playwright.py`, optional `infra/smoke_m4_api.py` (see [infra/README.md](../../infra/README.md)) |
| **Rules / skills docs** | [`.cursor/rules/`](../../.cursor/rules/) + [SKILLS_AND_HOOKS.md](../agent-runtime/SKILLS_AND_HOOKS.md); see [FILE_OWNERSHIP.md](../ownership/FILE_OWNERSHIP.md) |

## Carried forward from Milestone 3 and 4 *(inputs to M5)*

These are **explicit reconciliation or hardening targets**, not optional nice-to-haves, unless marked optional below.

| Source | ID / topic | Severity | M5 intent |
| --- | --- | --- | --- |
| M3 | **D1** — `POST .../resume` sets `status=queued` vs state machine `paused → running` | Medium | **Choose one:** amend [APPLICATION_STATE_MACHINE.md](../contracts/runtime/APPLICATION_STATE_MACHINE.md) + API docs to codify re-queue semantics, **or** change implementation to match the written matrix — planner-owned contract decision |
| M3 | **D2 / D3** — API pause / `state_transitioned` payload shapes differ from runtime | Low | Optional: unify or document producer-specific payloads in [EVENT_SCHEMAS.md](../contracts/events/EVENT_SCHEMAS.md) |
| M3 | **D4** — default pytest does not run full worker loop | Medium | Opt-in CI or integration job with `JOB_BOT_ENABLE_RUNTIME_WORKER_IN_TESTS=1` + fixture path **or** document manual acceptance path with evidence |
| M3 | **D5** — artifact `download` vs [API_CONTRACTS.md](../contracts/api/API_CONTRACTS.md) | Info | Close doc gap if still present |
| M3 | Restart-from-checkpoint | Partial | Add automated or scripted **process restart** recovery evidence where feasible |
| M4 | **SSE** — `EventSource` + `Last-Event-ID`; M4 noted “strengthen in M5 if flaky networks” | Medium | **SSE hardening:** reconnect policy, heartbeat/idle handling, server `id:` field consistency — may touch `backend/api/`, `frontend/`, contracts |
| M4 | **`resolution_type`** on manual task resolve | Info | Optional enum in [API_CONTRACTS.md](../contracts/api/API_CONTRACTS.md) + validation (breaking: coordinate UI) |
| M2 closeout (via M3) | Keyset / opaque cursors for events | Info | Optional if replay at scale becomes painful |

## Deliverables *(concrete)*

### 1. Observability and evidence

- Structured application logging: **correlation** with `request_id`, `run_id`, discovery run id where applicable; document field names and log levels.
- **Redaction** aligned with [LOCAL_CONFIG_FORMATS.md](../contracts/config/LOCAL_CONFIG_FORMATS.md) and master plan security notes (no secrets in operator-visible logs by default).
- **Artifact and trace policy** — retention, sampling, or size caps for Playwright traces, screenshots, DOM snapshots (defaults + env overrides); reference paths on disk and DB refs.
- **Operator debuggability** — “what happened last step?” answerable from **events + artifacts** without blind reruns (may be minimal export or documented SQL + file layout).

### 2. Testing and recovery

- **Integration tests** — discovery → queue → run → pause/resume (level of automation per [test matrix](#test-matrix-and-ci-policy)); respect worker stub vs opt-in worker.
- **Recovery tests** — cancel, failure classes, resume; align assertions with [ERROR_CODES.md](../contracts/errors/ERROR_CODES.md) and state machine after D1 resolution.
- **Replay / inspection** — minimal tooling or documented workflow (not a full observability product).

### 3. Anti-fragility (pacing / cooldowns)

- Implement or wire through **domain-scoped** pacing and cooldowns where contracts reference `RATE_LIMIT_*` (including discovery cooldown already mocked in tests — replace with policy-backed behavior where intended).
- Document tunable settings (env or settings module) and map outcomes to stable error codes.

### 4. Data safety

- **Backup / restore** scripts for Postgres; document artifact directories; update [infra/README.md](../../infra/README.md) with procedures and assumptions (paths, compose service names).

### 5. Governance (rules and skills/hooks)

- Replace placeholder [`.cursor/rules/README.md`](../../.cursor/rules/README.md) with an index pointing to **real** rule files (ownership, contracts-first workflow, secrets safety, milestone checks).
- Add at least one substantive rule file under `.cursor/rules/` (content TBD by planner/infra collaboration).
- Replace placeholder [SKILLS_AND_HOOKS.md](../agent-runtime/SKILLS_AND_HOOKS.md) with concrete hooks/skills roadmap (what exists globally vs what is repo-specific).

### 6. Contract and ownership hygiene *(as needed)*

- Batch planner-approved updates to `docs/contracts/*.md` for SSE, D1, optional `resolution_type`, and any new operator endpoints — **no casual drift**; follow [CONVENTIONS.md](../contracts/CONVENTIONS.md).
- Update [FILE_OWNERSHIP.md](../ownership/FILE_OWNERSHIP.md) if M5 assigns clear owners to `.cursor/rules/`, `docs/agent-runtime/`, or CI-adjacent governance paths (currently underspecified).

## Test matrix and CI policy *(recommended early deliverable)*

Define explicitly:

| Tier | Runs when | Examples |
| --- | --- | --- |
| **Default CI** | Every PR | Current: frontend build, pytest with stubbed worker, Playwright CLI smoke |
| **Opt-in integration** | Nightly, manual, or labeled job | Full worker, `demo_apply.html` loop, restart tests — gated by env and secrets |
| **Manual / operator** | Documented only | Live third-party portals |

This avoids **flaky CI** from live internet while still meeting recovery goals.

## Suggested work sequencing

1. Lock **test matrix** and D1/SSE decision points with planner (reduces rework).
2. **Logging + correlation + redaction** baseline; document artifact retention.
3. **Pacing/cooldown** implementation across relevant modules with contract mapping.
4. **Integration/recovery tests** with clear env gates; expand CI only when stable.
5. **Backup/restore** + infra README runbook.
6. **SSE hardening** (if in scope after matrix) with contract updates.
7. **Rules + skills/hooks** docs and **FILE_OWNERSHIP** patch if needed.
8. Planner **acceptance** and closeout table.

## Out of Scope

- Milestone 6: outreach queue, recruiter enrichment, adaptive learning (see [master plan](../../.cursor/plans/job-bot-architecture_f4c9bbe7.plan.md))
- Hosted multi-tenant deployment and external auth products
- Full SaaS APM, distributed tracing products, or log aggregation stacks
- Rewriting core contracts without planner/reviewer reconciliation
- Replacing Postgres event storage with MongoDB (not a current requirement per [infra/README.md](../../infra/README.md))

## Acceptance Criteria

- **Failure modes** — Documented paths exist to **reproduce, diagnose, and resume** common failures; where live portals are unacceptable in CI, **documented manual or fixture-backed** evidence is acceptable if the test matrix says so.
- **Evidence** — Operators can debug a failed run using **logs + persisted events + artifacts** without rerunning blindly from scratch.
- **Pacing** — Policies exist so repeated brittle failures against the same portal/domain are **throttled, cooled down, or concurrency-limited**, with outcomes reflected in `RATE_LIMIT_*` or related documented codes.
- **Data** — Backup/restore for local Postgres is **script-backed** and documented; artifact paths called out.
- **Governance** — `.cursor/rules/` and `SKILLS_AND_HOOKS.md` are **actionable**, not placeholders.
- **Contracts** — No unresolved **Medium** deviations (notably **D1**) left implicit: either fixed in code or formally documented in `docs/contracts/`.
- **Ownership** — [FILE_OWNERSHIP.md](../ownership/FILE_OWNERSHIP.md) respected; shared contracts updated only via planner-tracked changes.

## Handoff from Milestone 4

- Operator pain points: log noise, flaky SSE, recovery affordances, artifact size — feed prioritization for logging, SSE hardening, and retention.
- M4 closeout explicitly deferred: optional **`resolution_type` enum**, **SSE reconnect hardening**, formal **D1** amendment — carry into M5 deliverables or explicit “won’t fix” with rationale in closeout.

## Handoff to Milestone 6

- Stable operator workflow under stress; extension points for outreach and learning documented without destabilizing core pipelines.

## Ownership, dependency, and integration risks *(flagged conflicts)*

| Severity | Topic | Notes |
| --- | --- | --- |
| **High** | **D1 vs state machine** | Requires coordinated change across **planner** (contracts), **backend** (API), **browser** (worker), possibly **frontend** (UX if status semantics change) |
| **Medium** | **`.cursor/rules/` and `docs/agent-runtime/`** | Not listed in [FILE_OWNERSHIP.md](../ownership/FILE_OWNERSHIP.md); M5 should **assign owners** to avoid parallel incompatible edits (planner updates ownership doc) |
| **Medium** | **SSE hardening** | Touches API streaming, possibly **frontend** reconnect logic, and **contracts**; sequence after test matrix to avoid churn |
| **Medium** | **Pacing/cooldown** | Spans **backend/core**, **discovery**, **runtime**; needs a single policy owner (product/planner) and stable error mapping |
| **Medium** | **CI scope creep** | Full browser e2e against live sites risks flaky pipelines; use opt-in jobs or fixtures per [Test matrix](#test-matrix-and-ci-policy) |
| **Low** | **Optional `resolution_type` enum** | Breaking change for clients; coordinate **frontend** if implemented |

**Escalate early:** new persisted tables for metrics/policy; new public API routes; any change to default pytest worker stub behavior affecting all PRs.

## Reconciliation outcomes at closeout

*Planner/reviewer pass: 2026-04-16. Evidence: implementation in `backend/core/correlation.py`, `backend/core/logging_config.py`, `backend/api/main.py`; `backend/discovery/pacing.py`, `backend/discovery/pipeline.py`; `infra/backup_postgres.py`, `infra/restore_postgres.py`, `infra/backup_artifacts.py`, `infra/README.md`, `infra/TEST_MATRIX.md`, `infra/smoke_m5_paths.py`; `.github/workflows/ci.yml` (`integration_opt_in`); `tests/test_integration_recovery_m5.py`, `tests/test_integration_worker_opt_in.py`.*

| Area | Verdict | Notes / evidence |
| --- | --- | --- |
| Logging / correlation / redaction | **Pass** | `request_id` middleware + `ContextVar`s (`backend/core/correlation.py`); JSON or plain format with `request_id` / `run_id` / `discovery_run_id` (`backend/core/logging_config.py`, `SecretRedactingFilter`); `configure_logging` in app lifespan. |
| Events + artifacts debuggability | **Pass** | Recovery tests assert persisted `run_events` replay (`tests/test_integration_recovery_m5.py`); `JOB_BOT_ARTIFACT_DIR` documented in `infra/README.md`. |
| Integration & recovery tests | **Pass** | Default CI: `tests/test_integration_recovery_m5.py`. Opt-in: `workflow_dispatch` job `integration_opt_in` → `tests/test_integration_worker_opt_in.py` with `JOB_BOT_ENABLE_RUNTIME_WORKER_IN_TESTS=1` (`infra/TEST_MATRIX.md`). |
| Pacing / cooldown / `RATE_LIMIT_*` mapping | **Pass** | Discovery cooldown + domain pacing (`backend/discovery/pipeline.py`, `backend/discovery/pacing.py`, `domain_pacing_state` migration); codes `RATE_LIMIT_DISCOVERY_COOLDOWN`, `RATE_LIMIT_DOMAIN_THROTTLED`; settings `discovery_cooldown_seconds`, `domain_pacing_enabled`. |
| Backup / restore (Postgres + artifacts) | **Pass** | `infra/backup_postgres.py`, `infra/restore_postgres.py`, `infra/backup_artifacts.py`, runbook § *Backup and restore* in `infra/README.md`. |
| SSE / stream reliability | **Partial** | Contracts: `retry: 3000`, `Last-Event-ID` ([API_CONTRACTS.md](../contracts/api/API_CONTRACTS.md) § stream). Frontend uses `EventSource` + reconnect by spec (`frontend/src/hooks/useRunEventStream.ts`). **Deferred:** custom backoff UX, richer `STREAM_*` surfacing in UI — optional later milestone. |
| M3 D1 (`resume` → `queued`) | **Pass** | **Reconciled in contracts:** `paused` → `queued` allowed for control-plane resume; [APPLICATION_STATE_MACHINE.md](../contracts/runtime/APPLICATION_STATE_MACHINE.md) matrix + [API_CONTRACTS.md](../contracts/api/API_CONTRACTS.md) `POST .../resume` normative `status` text. Tests: `test_post_resume_from_paused_requeues_run_documented_d1_surface`. |
| M4 follow-ups (`resolution_type`, SSE notes) | **Deferred** | `resolution_type` remains a free-form request field in API contracts; enum is optional future. SSE: see partial row above. |
| Rules & skills/hooks docs | **Pass** | [`.cursor/rules/README.md`](../../.cursor/rules/README.md), [contract-and-ownership.md](../../.cursor/rules/contract-and-ownership.md), [SKILLS_AND_HOOKS.md](../agent-runtime/SKILLS_AND_HOOKS.md), [`.cursor/skills/README.md`](../../.cursor/skills/README.md). |
| `FILE_OWNERSHIP.md` updates for rules paths | **Pass** | Planner-owned `docs/agent-runtime/`, `.cursor/rules/`, `.cursor/skills/` added ([FILE_OWNERSHIP.md](../ownership/FILE_OWNERSHIP.md)). |
| Contract drift review | **Pass** | [docs/contracts/README.md](../contracts/README.md) status updated; `DB_SCHEMA_STUBS.md` includes `domain_pacing_state`; D1 drift closed. |

### Deferred follow-ups (non-blocking)

| Item | Rationale |
| --- | --- |
| `resolution_type` enum | Optional product tightening; coordinate API + frontend when needed. |
| Default CI: full `demo_apply.html` worker loop | Risk/flake tradeoff; `TEST_MATRIX.md` keeps worker-heavy paths opt-in or manual. |
| Automated process-restart recovery test | No stable public-only hook in tests-only scope; manual/scripted evidence acceptable per matrix. |
| Keyset event cursors at scale | Deferred from M2/M3; revisit if replay performance requires it. |

## Acceptance criteria evaluation *(M5 closeout)*

| Criterion | Result | Notes |
| --- | --- | --- |
| Failure modes — reproduce, diagnose, resume | **Pass** | API-level recovery + cancel + resume path covered in tests; live portals out of default CI per matrix. |
| Evidence — logs + events + artifacts | **Pass** | Correlation logging + redaction; event replay tests; artifact dir in runbook. |
| Pacing — throttling / cooldown | **Pass** | Discovery + domain pacing wired to `RATE_LIMIT_*` families. |
| Data — backup/restore script-backed | **Pass** | Postgres + tarball scripts and `infra/README.md`. |
| Governance — rules + skills | **Pass** | Non-placeholder rules index + skills/hooks doc; ownership updated. |
| Contracts — D1 not implicit | **Pass** | State machine + API contracts amended; `DB_SCHEMA_STUBS` updated for pacing table. |
| Ownership | **Pass** | `FILE_OWNERSHIP.md` reflects planner-owned governance paths. |

## Related milestones

- Previous: [Milestone 4](MILESTONE_4.md)
- Next: Milestone 6 (outreach and learning) — [master plan](../../.cursor/plans/job-bot-architecture_f4c9bbe7.plan.md) *(no `MILESTONE_6.md` in repo yet)*

## Change Log

- Seeded by planner/reviewer agent for M5 kickoff: purpose, owners, dependencies, deliverables, acceptance criteria, handoffs, closeout template.
- **Finalized for execution:** master plan alignment; [current repo baseline](#current-repo-baseline) (CI, Postgres events, worker stub); explicit M3/M4 carryover table; concrete deliverables; test matrix policy; ownership/conflict flags; expanded closeout template; governance/FILE_OWNERSHIP gap called out.
- **M5 closeout:** Status `Accepted (M5 closeout)`; planner reconciliation of D1 in `APPLICATION_STATE_MACHINE.md` + `API_CONTRACTS.md`; `DB_SCHEMA_STUBS.md` (`domain_pacing_state`); `docs/contracts/README.md` index; `.cursor/rules/` + `SKILLS_AND_HOOKS.md` + `FILE_OWNERSHIP.md`; filled reconciliation and acceptance tables; master plan todo `milestone-5` completed.
