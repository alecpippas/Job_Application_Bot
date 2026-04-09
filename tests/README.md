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

## Future

- integration tests (full discovery against real connectors)
- browser runtime tests
- recovery and failure-flow tests
