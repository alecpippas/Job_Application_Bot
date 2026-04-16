# Tests

## Milestone 2 / 2.1 contract-style API tests

`test_api_contracts_m2.py` asserts:

- `GET /health` shape (not the `/api` JSON envelope)
- Success envelope: `data`, `error: null`, `meta.request_id`, `meta.timestamp`
- Error envelope: `data: null`, `error.code`, `error.message`, `error.details`, `meta`
- Pagination list shape: `items`, `next_cursor`, `has_more` on `GET /api/jobs` and `GET /api/applications`
- Selected status codes and codes from `docs/contracts/errors/ERROR_CODES.md`
- **M2.1:** invalid `intent` → `DISCOVERY_INTENT_INVALID` (422)
- **Legacy discovery:** `POST /api/discovery-runs` without `intent`, monkeypatched env connector fetch, `dry_run` completes; `GET /api/discovery-runs/{id}` includes extended M2.1 progress fields (`sub_phase`, `resolution_strategy`, counters, `intent_summary`, …)

Run from the repository root (Postgres + migrations through M2.1 revision; same as local API):

```powershell
pip install -e ".[dev]"
pytest tests/test_api_contracts_m2.py -q
```

If Postgres is not running, tests **skip** with a clear message.

See `docs/handoffs/M2_1_INFRA_QA_HANDOFF.md` for migration revision and suggested follow-up tests (intent-path mocks).

## Milestone 3 (run control + Playwright smoke)

- `test_api_contracts_m3.py` — `POST /api/application-runs/start`, pause/resume/cancel semantics vs [APPLICATION_STATE_MACHINE.md](../docs/contracts/runtime/APPLICATION_STATE_MACHINE.md), `GET` run + `GET` events replay envelope vs [API_CONTRACTS.md](../docs/contracts/api/API_CONTRACTS.md), SSE `404` for missing run.
- `test_playwright_chromium_launch_smoke` is in the same file (marker `playwright_ci`): launches Chromium headless (requires `playwright install chromium`).
- Background worker is **stubbed** during pytest by default so run rows stay `queued` for transition tests; set `JOB_BOT_ENABLE_RUNTIME_WORKER_IN_TESTS=1` to exercise the real thread (see `infra/PLAYWRIGHT_CI.md`).

```powershell
pip install -e ".[dev]"
playwright install chromium
pytest tests/test_api_contracts_m3.py -q
```

## Milestone 5 (recovery + opt-in worker)

- **[infra/TEST_MATRIX.md](../infra/TEST_MATRIX.md)** — CI tiers, env gates, acceptance mapping.
- `test_integration_recovery_m5.py` — cancel/replay events, resume-from-paused (DB-seeded) surface for D1, manual-task gate (`MANUAL_TASKS_UNRESOLVED`); runs in **default** CI (worker stubbed).
- `test_integration_worker_opt_in.py` — only when `JOB_BOT_ENABLE_RUNTIME_WORKER_IN_TESTS=1` (local or manual `workflow_dispatch` job in CI).

## Future

- integration tests (full discovery against real connectors)
- end-to-end browser runs against fixture HTML (with worker enabled) when stable for opt-in CI
