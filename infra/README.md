# Local infrastructure

## Docker Compose (Postgres + Qdrant)

From the repository root:

```bash
docker compose -f infra/docker-compose.yml up -d
```

Default connection string for the API (see `JOB_BOT_DATABASE_URL`):

`postgresql+psycopg://postgres:postgres@localhost:5432/jobbot`

Qdrant HTTP API: `http://localhost:6333` (set `JOB_BOT_QDRANT_URL` if different).

## Migrations

With dependencies installed and `PYTHONPATH` set to the repo root (via 'pip install -e .'):

```bash
alembic -c backend/db/alembic.ini upgrade head
```

## MongoDB

Append-only event storage in MongoDB is **not** required for Milestone 2. The backend persists run events in Postgres (`run_events`) for replay and SSE projections.

## Milestone 2 smoke script

Requires **API already running** (`uvicorn backend.api.main:app --host 127.0.0.1 --port 8000`), Postgres up, and migrations applied.

From the repository root (after `pip install -e .`):

```powershell
python infra/smoke_m2.py
```

Options:

- `--skip-discovery` — only `GET /health` and a Postgres `SELECT 1` (plus optional Qdrant warning).
- `--check-qdrant` — warn if `JOB_BOT_QDRANT_URL` (default `http://localhost:6333`) does not respond.
- `--discovery-kind legacy|intent` — **legacy** (default): env-scoped connectors; **intent**: M2.1 intent-first body (see `docs/milestones/MILESTONE_2_1.md`, `docs/architecture/DISCOVERY_INTENT_AND_RESOLUTION.md`).
- `--intent-dry-run` — with `--discovery-kind intent`, POST with `dry_run: true` (resolution still runs until the pipeline’s dry-run exit).
- `--allow-missing-discovery-sources` — if discovery fails **only** with `DISCOVERY_SOURCE_UNAVAILABLE`, exit **2** instead of **1**.
- `--discovery-timeout SECONDS` — default `180` for polling `GET /api/discovery-runs/{id}`.

Wrappers: `infra/smoke.ps1` (PowerShell) and `infra/smoke.sh` (bash).

**Full green legacy run:** configure connector env vars (see `.env.example`, `backend/README.md`). **Intent runs:** prefer `JOB_BOT_SERPAPI_API_KEY` and/or explicit `target_companies` with resolvable careers/ATS signals; see `docs/handoffs/M2_1_INFRA_QA_HANDOFF.md` section 4b.

## Milestone 3: Playwright and CI parity

- **Install path (local = CI):** [PLAYWRIGHT_CI.md](PLAYWRIGHT_CI.md) — `pip install -e ".[dev]"` then `playwright install --with-deps chromium` on Linux CI or `playwright install chromium` locally.
- **CLI smoke** (no API required): `python infra/smoke_m3_playwright.py`
- **GitHub Actions:** `.github/workflows/ci.yml` runs migrations, `pytest tests/`, and the CLI smoke script.

Contract-style run-control tests live under `tests/test_api_contracts_m3.py`; the default pytest session **disables** the background runtime worker (see `tests/conftest.py`) so M3 API tests do not race Playwright.

## Milestone 4: operator UI build and quick checks

### Before you push (local)

From the repository root, with Postgres up, migrations applied, and the API listening on `http://127.0.0.1:8000` (see [Milestone 4](../docs/milestones/MILESTONE_4.md) and [frontend/README.md](../frontend/README.md)):

```bash
cd frontend && npm ci && npm run build
```

That matches what CI enforces for the UI: a production build must succeed (`tsc -b` and `vite build`). Use `npm run dev` while iterating; run the build before opening a PR so TypeScript and bundling errors do not slip through. When you change `package.json`, run `npm install` locally to refresh `package-lock.json`, then commit the lockfile.

### Optional API smoke (requires running backend)

After the API is up, a small HTTP check (health + `/api/profile` envelope or `PROFILE_NOT_FOUND`):

```bash
python infra/smoke_m4_api.py
```

This is intended for local or manual smoke, not as a substitute for M5 browser e2e. CI does **not** start the API for this script; the main pipeline already exercises HTTP contracts via `pytest tests/`.
