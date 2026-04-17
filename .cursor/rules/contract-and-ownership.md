# Contract-first development and ownership

## Scope

Applies to all changes in this repository. Authoritative boundaries: `docs/ownership/FILE_OWNERSHIP.md`, `docs/contracts/README.md`, and the [project plan](../plans/job-bot-architecture_f4c9bbe7.plan.md).

## Rules

- **Contracts before code** — Public HTTP shapes, run lifecycle semantics, error codes, and event projections are defined in `docs/contracts/`. Do not invent new API fields, status values, or error codes in application code without a matching contract update (planner/reviewer for shared docs).
- **Stay in your lane** — Only edit directories you own per `FILE_OWNERSHIP.md`. Shared interfaces (`docs/contracts/`, selected `backend/contracts/` Python mirrors) change only through explicit contract-update tasks or planner approval.
- **Flag drift** — If implementation and docs disagree, stop and reconcile (or open a planner-tracked fix) instead of silently “fixing” the code away from the contract.
- **Secrets** — Do not commit real credentials. Local secrets live in ignored paths described in `docs/contracts/config/LOCAL_CONFIG_FORMATS.md`.

## Milestone checks

- For milestone work, read the relevant `docs/milestones/MILESTONE_*.md` and acceptance criteria before claiming done.
- Infra/QA and CI changes belong under `infra/`, `tests/`, and `.github/workflows/` per the milestone doc.
