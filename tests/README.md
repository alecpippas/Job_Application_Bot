# Tests

## Milestone 2 contract-style API tests

`test_api_contracts_m2.py` asserts:

- `GET /health` shape (not the `/api` JSON envelope)
- Success envelope: `data`, `error: null`, `meta.request_id`, `meta.timestamp`
- Error envelope: `data: null`, `error.code`, `error.message`, `error.details`, `meta`
- Pagination list shape: `items`, `next_cursor`, `has_more` on `GET /api/jobs` and `GET /api/applications`
- Selected status codes and codes from `docs/contracts/errors/ERROR_CODES.md`
- `POST /api/discovery-runs` with a monkeypatched fetch (no external network) completes `dry_run` in `completed`

Run from the repository root (Postgres required; same as local API):

```powershell
pip install -e ".[dev]"
pytest tests/test_api_contracts_m2.py -q
```

If Postgres is not running, tests **skip** with a clear message.

## Future

- integration tests (full discovery against real connectors)
- browser runtime tests
- recovery and failure-flow tests
