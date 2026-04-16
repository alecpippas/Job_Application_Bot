# Playwright install path (local and CI)

This repository uses **Playwright for Python** (`playwright` on PyPI), declared in the root `pyproject.toml` alongside the FastAPI stack. Browser binaries are **not** bundled in the wheel; install them with the Playwright CLI after `pip install`.

## Canonical steps (keep CI and local aligned)

From the **repository root**:

1. **Install the app and dev test tools**

   ```bash
   pip install -e ".[dev]"
   ```

2. **Install Chromium** (and on Linux in CI, system dependencies)

   - **Linux (including GitHub Actions `ubuntu-latest`):**

     ```bash
     playwright install --with-deps chromium
     ```

   - **Windows / macOS (typical local dev):**

     ```bash
     playwright install chromium
     ```

     If launch fails with missing shared libraries on Linux/WSL, use the `--with-deps` variant from the Linux section.

3. **Verify** (optional; same checks CI runs)

   ```bash
   pytest tests/test_api_contracts_m3.py::test_playwright_chromium_launch_smoke -q
   python infra/smoke_m3_playwright.py
   ```

## CI wiring

Workflow: [.github/workflows/ci.yml](../.github/workflows/ci.yml)

- **Frontend (Milestone 4):** a separate job builds the operator UI under `frontend/` (`npm ci`, `npm run build`; uses `frontend/package-lock.json`).
- **Python tests:** sets `JOB_BOT_DATABASE_URL` for the job container to reach the Postgres service.
- Runs `pip install -e ".[dev]"`, `playwright install --with-deps chromium`, Alembic `upgrade head`, then full `pytest tests/` plus `infra/smoke_m3_playwright.py`.

## Pytest and the runtime worker

API contract tests stub the background application-run worker by default so run-control assertions are deterministic. To run pytest **with** the real Playwright worker thread:

```bash
set JOB_BOT_ENABLE_RUNTIME_WORKER_IN_TESTS=1
pytest tests/ -v
```

(Default unset: worker stub; see `tests/conftest.py`.)

## Related docs

- Milestone scope: `docs/milestones/MILESTONE_3.md`
- Runtime/browser ownership: `docs/ownership/FILE_OWNERSHIP.md`
