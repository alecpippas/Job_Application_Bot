# Skills and hooks (Job Application Bot)

## Purpose

This document defines how **Cursor skills** (reusable agent instructions) and **hooks** (automation around agent or editor events) **should** be used for this repo, and where global vs repo-specific assets live.

## Status

- Current status: `Approved (Milestone 5 governance baseline)`
- Owner: planner/reviewer agent (with Infra/QA for CI-related hooks)

## Global vs repository-specific

| Layer | Location | Notes |
| --- | --- | --- |
| **User / global Cursor skills** | User’s Cursor skills directory (see Cursor docs) | Cross-project patterns, not committed here. |
| **Repository rules** | `.cursor/rules/` | Committed; loaded for agents working in this workspace. |
| **Repository skills placeholder** | `.cursor/skills/README.md` | Optional future **project** skills (e.g. “run contract tests”) — add when you add real skill files. |
| **CI hooks** | `.github/workflows/` | Not Cursor hooks; use for pytest, build, opt-in integration. |

## Recommended hooks (future)

- **Pre-commit / pre-push** (optional): `pytest tests/ -q` on touched Python paths; `npm run build` when `frontend/` changes. Implement via local git hooks or CI only—do not block contributors without documenting in `infra/TEST_MATRIX.md`.
- **Cursor hooks** (optional): If Cursor exposes `hooks.json` for this repo, prefer validation that does not duplicate CI (e.g. fast lint). See Cursor documentation for the current hook schema.

## Recommended skills (future)

| Skill idea | Value |
| --- | --- |
| Contract diff checker | Summarize `docs/contracts/` vs `backend/api`/`backend/contracts` drift before merge. |
| Milestone acceptance | Run through checklist from `docs/milestones/MILESTONE_*.md` for the active milestone. |
| Infra smoke | Run `infra/smoke_m4_api.py` / documented smoke scripts when API contracts change. |

## Escalation

- **Shared contract edits** — Planner/reviewer or explicit contract-update milestone; see `docs/contracts/CONVENTIONS.md`.
- **Ownership conflicts** — Resolve via `FILE_OWNERSHIP.md` update (planner) before parallel agents rewrite the same trees.

## Related documents

- [File ownership](../ownership/FILE_OWNERSHIP.md)
- [Contracts index](../contracts/README.md)
- [infra/TEST_MATRIX.md](../../infra/TEST_MATRIX.md)

## Change Log

- Milestone 5: Replaced placeholder with actionable governance baseline, global vs repo table, and future skill/hook backlog.
