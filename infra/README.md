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

With dependencies installed and `PYTHONPATH` set to the repo root:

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
- `--allow-missing-discovery-sources` — if discovery fails with `DISCOVERY_SOURCE_UNAVAILABLE`, exit **2** instead of **1** (useful when no `JOB_BOT_DISCOVERY_*` env vars are set).
- `--discovery-timeout SECONDS` — default `180` for polling `GET /api/discovery-runs/{id}`.

Wrappers: `infra/smoke.ps1` (PowerShell) and `infra/smoke.sh` (bash).

Configure at least one discovery source for a full green run (see `backend/README.md` and `docs/milestones/MILESTONE_2.md`).
