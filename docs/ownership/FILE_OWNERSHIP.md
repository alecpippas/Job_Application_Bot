# File Ownership

## Agent Directory Ownership

- Planner/Reviewer agent owns:
  - `docs/architecture/`
  - `docs/milestones/`
  - `docs/ownership/`
  - `docs/contracts/`
  - `docs/agent-runtime/`
  - `.cursor/plans/`
  - `.cursor/rules/`
  - `.cursor/skills/` (index and repo-scoped skill docs only; user-global Cursor skills live outside the repo)
- Backend/Data agent owns:
  - `backend/api/`
  - `backend/core/`
  - `backend/db/`
  - `backend/discovery/`
  - `backend/storage/`
  - backend implementation files under `backend/contracts/`
- Browser Automation Builder agent owns:
  - `backend/runtime/`
  - `backend/browser/`
  - domain overrides under backend runtime/browser scopes
- Frontend agent owns:
  - `frontend/`
- Infra/QA agent owns:
  - `infra/`
  - `tests/`

## Shared Interface Files (Read by All, Rewrite by Contract Process)

- `backend/contracts/`
- `docs/contracts/`
- `docs/contracts/runtime/APPLICATION_STATE_MACHINE.md`
- `docs/contracts/errors/ERROR_CODES.md`

## Edit Rules

- Agents may read any directory.
- Agents should only rewrite files in owned directories.
- Shared interface files are updated only by explicit contract-update tasks or planner/reviewer approval.
