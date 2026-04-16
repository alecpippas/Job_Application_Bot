# Milestone 5: Observability, Recovery, and QA Hardening

## Purpose

Raise the system from “works locally with a dashboard” to **debuggable, repeatable, and resilient** operation: **structured logging and traces**, reliable **artifact and event trails**, **integration and recovery tests** across discovery, runtime, and resume flows, **rate limiting / pacing / cooldowns** to reduce brittle portal failures, **backup/restore** for local Postgres and artifacts, and **governance docs** for Cursor rules and agent skills/hooks—without expanding into outreach or adaptive learning (Milestone 6 in the [master plan](../../.cursor/plans/job-bot-architecture_f4c9bbe7.plan.md) only).

## Status

- Current status: `Not started` (seeded for planner/reviewer kickoff)
- Milestone owner: **planner/reviewer agent** (milestone doc, contract reconciliation when scope touches `docs/contracts/`)
- Execution leads: **infra/QA agent** (primary); **planner/reviewer agent** (rules/skills index, cross-cutting acceptance)

**Prerequisite:** [Milestone 4](MILESTONE_4.md) is **`Accepted (M4 closeout)`**. Carry forward [Milestone 3](MILESTONE_3.md) deviation notes **D1–D6** and M4 follow-ups (e.g. optional `resolution_type` enum, SSE reconnect hardening) as inputs to this milestone.

## Primary Owners

- **infra/QA agent** — `infra/`, `tests/`; CI workflows; smoke and integration scripts; backup/restore tooling; load/pacing tests where owned
- **planner/reviewer agent** — `docs/milestones/`, `docs/contracts/` when M5 work requires normative updates; `.cursor/plans/`; coordination of cross-agent sequencing

## Supporting Reviewers / Roles

- **backend/data agent** — API or core changes for observability endpoints, rate limits, or persistence that stay within [FILE_OWNERSHIP.md](../ownership/FILE_OWNERSHIP.md)
- **browser automation builder agent** — runtime/browser instrumentation, trace retention hooks, recovery paths in `backend/runtime/`, `backend/browser/`
- **frontend agent** — operator-facing diagnostics or settings surfaces only if explicitly in scope (keep M5 thin; prefer API + logs first)

## Depends On

- [Milestone 0](MILESTONE_0.md) through [Milestone 4](MILESTONE_4.md) accepted baselines
- [docs/ownership/FILE_OWNERSHIP.md](../ownership/FILE_OWNERSHIP.md)
- [.cursor/plans/job-bot-architecture_f4c9bbe7.plan.md](../../.cursor/plans/job-bot-architecture_f4c9bbe7.plan.md) (Milestone 5 scope)
- Authoritative contracts below (read-only until this milestone defines changes)

## Authoritative Documents

| Document | Role in M5 |
| --- | --- |
| [docs/contracts/README.md](../contracts/README.md) | Contract index; change control |
| [EVENT_SCHEMAS.md](../contracts/events/EVENT_SCHEMAS.md) | Event families, projections, log correlation |
| [ERROR_CODES.md](../contracts/errors/ERROR_CODES.md) | `RATE_LIMIT_*`, `STREAM_*`, failure taxonomy for dashboards and alerts |
| [API_CONTRACTS.md](../contracts/api/API_CONTRACTS.md) | Public surfaces for any new health/metrics or operator endpoints |
| [APPLICATION_STATE_MACHINE.md](../contracts/runtime/APPLICATION_STATE_MACHINE.md) | Recovery and transition tests; optional reconciliation of M3 D1 (`resume` → `queued`) |
| [RUNTIME_CONTRACTS.md](../contracts/runtime/RUNTIME_CONTRACTS.md) | Checkpoints, artifacts, failure reports |
| [CONVENTIONS.md](../contracts/CONVENTIONS.md) | Naming and precedence |
| [infra/README.md](../../infra/README.md), [infra/PLAYWRIGHT_CI.md](../../infra/PLAYWRIGHT_CI.md) | Local and CI conventions |

**Planner-owned product docs (non-contract):**

| Document | Role in M5 |
| --- | --- |
| [.cursor/rules/README.md](../../.cursor/rules/README.md) | Rules index for contributors and agents |
| [docs/agent-runtime/SKILLS_AND_HOOKS.md](../agent-runtime/SKILLS_AND_HOOKS.md) | Skills and hooks plan |

## Implementation Targets (by owner)

| Area | Typical paths |
| --- | --- |
| Tests & CI | `tests/`, `.github/workflows/` |
| Scripts & local ops | `infra/` (smoke, backup/restore, compose helpers) |
| Backend instrumentation | `backend/core/` (logging, settings), `backend/api/` (optional endpoints), `backend/runtime/`, `backend/browser/` |
| Docs | `docs/qa/` or `docs/architecture/` **only if** created under planner direction; prefer extending existing contract/infra docs first |

## Deliverables

### Observability and evidence

- **Structured logging** — correlation with `request_id`, run id, and discovery run id where applicable; redaction rules aligned with [LOCAL_CONFIG_FORMATS.md](../contracts/config/LOCAL_CONFIG_FORMATS.md) and security posture from the master plan
- **Browser artifacts** — retention or sampling policy for traces, screenshots, DOM snapshots (documented; implementation may be filesystem + DB refs)
- **Decision / event trails** — operator can answer “what happened last step?” from persisted events + artifacts without rerunning blindly

### Testing and recovery

- **Integration tests** — discovery → queue → run → pause/resume paths (level of automation TBD; may require worker opt-in env flags per [tests/conftest.py](../../tests/conftest.py) patterns)
- **Recovery tests** — resume after pause, cancel, and simulated failure classes covered in `ERROR_CODES.md`
- **Replay or inspection tooling** — minimal “replay last N events” or export for debugging (scope: local operator, not a hosted observability product)

### Anti-fragility

- **Rate limiting, pacing, cooldowns** — domain-scoped where contracts already reference `RATE_LIMIT_*` families; document policy in settings or `docs/contracts` as needed
- **Backoff / retry** boundaries — clear separation between retryable and non-retryable codes per [ERROR_CODES.md](../contracts/errors/ERROR_CODES.md)

### Data safety

- **Backup / restore** — scripts for Postgres (and optionally artifact directory paths) documented in `infra/README.md`

### Governance

- **Cursor rules** — meaningful entries under `.cursor/rules/` beyond placeholders; link from `.cursor/rules/README.md`
- **Skills / hooks plan** — update [docs/agent-runtime/SKILLS_AND_HOOKS.md](../agent-runtime/SKILLS_AND_HOOKS.md) with concrete next steps (not vapor)

## Suggested Work Sequencing

1. Inventory gaps from M4 closeout and operator pain (flaky SSE, log noise, D1 contract alignment).
2. Define **test matrix** (which flows run in CI vs manual/opt-in) to avoid flaky third-party sites.
3. Implement **logging + correlation** and document **artifact retention** defaults.
4. Add or extend **integration/recovery tests** in `tests/` with clear env gates.
5. Implement **pacing/cooldown** hooks and document operator-tunable settings.
6. Add **backup/restore** scripts and a short runbook in `infra/`.
7. Finalize **rules + skills/hooks** docs and planner acceptance.

## Out of Scope

- Outreach queue, recruiter enrichment, adaptive learning (Milestone 6 — master plan; `MILESTONE_6.md` not seeded yet)
- Hosted multi-tenant deployment, external auth products
- Full APM/SaaS observability stack (keep local-first)
- Rewriting core contracts without planner/reviewer reconciliation

## Acceptance Criteria

- **Failure modes** — Documented paths exist to reproduce, diagnose, and **resume** common failures (manual steps acceptable where live portals are out of scope).
- **Evidence** — Enough **logs + artifacts + events** to debug a failed application run without blindly rerunning from scratch.
- **Pacing** — Policies exist so repeated brittle failures against the same portal are **throttled or cooled down** per contract error families.
- **Data** — Backup/restore procedure for local stores is **documented and script-backed** at least for Postgres.
- **Governance** — Rules README and skills/hooks doc reflect **actionable** guidance, not empty placeholders.
- **Ownership** — Changes respect [FILE_OWNERSHIP.md](../ownership/FILE_OWNERSHIP.md); contract updates go through planner/reviewer.

## Handoff From Milestone 4

- M4 reconciliation follow-ups: optional **`resolution_type` enum** in [API_CONTRACTS.md](../contracts/api/API_CONTRACTS.md); **SSE reconnect** robustness; formal amendment of **resume → `queued`** vs [APPLICATION_STATE_MACHINE.md](../contracts/runtime/APPLICATION_STATE_MACHINE.md) if product requires it.
- Operator pain points collected during M4 UAT (feed into test matrix and logging priorities).

## Handoff To Milestone 6

- Stable operator workflow under stress; extension points for outreach and learning documented without destabilizing core pipelines.

## Ownership and Dependency Notes

| Topic | Owner |
| --- | --- |
| `infra/`, `tests/` | infra/QA |
| `docs/contracts/*.md` | planner/reviewer (or explicit contract-update task) |
| `backend/runtime/`, `backend/browser/` | browser automation builder |
| `backend/api/`, `backend/core/`, `backend/db/` | backend/data |
| `.cursor/rules/`, agent-runtime docs | planner/reviewer + infra/QA as co-authors for CI/rules content |

**Escalate early:** Flaky CI requiring live internet; schema changes for new observability tables; any new public API surface.

## Reconciliation Outcomes at Closeout

*To be completed by planner/reviewer at Milestone 5 acceptance.*

| Area | Verdict | Notes / evidence |
| --- | --- | --- |
| Logging / correlation | TBD | |
| Integration & recovery tests | TBD | |
| Pacing / cooldown | TBD | |
| Backup / restore | TBD | |
| Rules & skills/hooks docs | TBD | |
| Contract drift | TBD | vs `docs/contracts/` |

## Related Milestones

- Previous: [Milestone 4](MILESTONE_4.md)
- Next: Milestone 6 (outreach and learning) — [.cursor/plans/job-bot-architecture_f4c9bbe7.plan.md](../../.cursor/plans/job-bot-architecture_f4c9bbe7.plan.md) *(no `MILESTONE_6.md` in repo yet)*

## Change Log

- Seeded by planner/reviewer agent for M5 kickoff: purpose, owners, dependencies, deliverables, acceptance criteria, handoffs, closeout template.
