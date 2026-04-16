# Test matrix and CI policy (Milestone 5)

This document is the Infra/QA normative map for **what runs where**, aligned with [docs/milestones/MILESTONE_5.md](../docs/milestones/MILESTONE_5.md) § *Test matrix and CI policy* and *Acceptance Criteria*.

## Tiers

| Tier | When it runs | Purpose | Coupling to live portals |
| --- | --- | --- | --- |
| **Default PR CI** | Every push/PR to `main` or `master` | Fast, deterministic regression: frontend build, Postgres migrations, pytest with **stubbed** runtime worker, Playwright CLI smoke | None |
| **Opt-in integration** | Manual `workflow_dispatch` on CI (see `.github/workflows/ci.yml` job `integration_opt_in`) | Exercises code paths that need `JOB_BOT_ENABLE_RUNTIME_WORKER_IN_TESTS=1` (real worker thread on app lifespan — see gaps below) | None for current opt-in tests; full `demo_apply.html` / process-restart loops stay **manual or future nightly** until stable |
| **Manual / operator** | Documented only | Live third-party ATS/careers sites, proprietary credentials, ad hoc debugging | Full (explicitly out of default CI) |

## Environment gates

| Variable | Default in tests | Meaning |
| --- | --- | --- |
| `JOB_BOT_ENABLE_RUNTIME_WORKER_IN_TESTS` | unset / `0` | `tests/conftest.py` replaces `start_worker_thread` with a no-op stub so run-control API tests stay deterministic |
| `JOB_BOT_ENABLE_RUNTIME_WORKER_IN_TESTS` | `1` / `true` / `yes` | Stub **not** applied; `TestClient` lifespan starts the **real** background worker (Playwright-capable). Use only in opt-in or local runs |

Other settings follow `backend/core/settings.py` (e.g. `JOB_BOT_DATABASE_URL`, `JOB_BOT_ARTIFACT_DIR`).

## Pytest markers

| Marker | Meaning |
| --- | --- |
| `playwright_ci` | Chromium launch smoke (`tests/test_api_contracts_m3.py`) |
| `integration_worker` | Requires `JOB_BOT_ENABLE_RUNTIME_WORKER_IN_TESTS=1` — see `tests/test_integration_worker_opt_in.py` |

## Milestone 5 acceptance mapping

| MILESTONE_5.md reference | How this matrix + repo deliver it |
| --- | --- |
| § *Failure modes* — reproduce, diagnose, resume; fixture/manual where CI cannot | Default CI covers API-level cancel + replay; opt-in/manual tiers documented for worker-heavy and portal cases |
| § *Evidence* — logs + events + artifacts | Recovery tests assert **persisted run events** after cancel; artifact paths documented in `infra/README.md` |
| § *Data* — backup/restore script-backed Postgres + artifact paths | `infra/backup_postgres.py`, `infra/restore_postgres.py`, `infra/backup_artifacts.py` + runbook in `infra/README.md` |
| § *Test matrix and CI policy* | This file + CI workflow split (default vs `workflow_dispatch` opt-in) |
| § *Integration tests* / § *Recovery tests* | `tests/test_integration_recovery_m5.py` (default CI); `tests/test_integration_worker_opt_in.py` (opt-in env) |
| § *Pacing* — `RATE_LIMIT_*` | Not asserted in default CI (requires stable policy surfaces); [ERROR_CODES.md](../docs/contracts/errors/ERROR_CODES.md) is the contract source for when backend exposes them |

## Known gaps (explicit)

| Gap | Impact |
| --- | --- |
| **D1** (`POST .../resume` → `status=queued` vs state machine `paused → running`) | API behavior is testable (see recovery tests). Contract reconciliation remains **planner-owned** per M5 |
| **Full `demo_apply.html` e2e** in CI | Needs coordinator + worker stability; kept **manual** until opt-in job is proven stable |
| **Process restart** recovery | No stable public hook in tests-only scope; **scripted/manual** evidence per M5 |
| **SSE reconnect** hardening | Often touches `backend/` + `frontend/`; track under M5 SSE item — not duplicated here |

## Related

- [infra/README.md](README.md) — Compose, migrations, backup/restore runbook
- [infra/PLAYWRIGHT_CI.md](PLAYWRIGHT_CI.md) — Playwright install parity
- [tests/README.md](../tests/README.md) — How to run pytest locally
- [`.github/workflows/ci.yml`](../.github/workflows/ci.yml) — Job definitions
