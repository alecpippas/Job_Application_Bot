# Backend (Milestone 2 + M2.1 discovery + Milestone 3 runtime)

Python control plane: FastAPI, SQLAlchemy + Alembic (Postgres), Qdrant embeddings, OpenAI embeddings, intent-driven discovery with runtime ATS resolution, local config loading, and a **Playwright application-run worker** (`backend/runtime/`, `backend/browser/`).

## Prerequisites

- Python 3.11+
- Postgres 16 (see `infra/docker-compose.yml`)
- Qdrant (same compose file)
- Optional: `OPENAI_API_KEY` or `JOB_BOT_OPENAI_API_KEY` for embeddings and semantic ranking

## Install

From the repository root:

```powershell
pip install -e .
playwright install chromium
```

## Application run worker (Milestone 3)

Starting the API (`uvicorn` as below) also starts a background thread that claims `application_runs` in `queued`, drives them to completion per `docs/contracts/runtime/APPLICATION_STATE_MACHINE.md`, appends `run_events`, checkpoints, and uses Playwright for observe → plan → act → verify.

- **Reference fixture:** `backend/runtime/fixtures/demo_apply.html` — set a job’s `canonical_url` to a `file://` URI pointing at this file (use `Path(...).as_uri()` on Windows) to exercise a full submit + verification path without a live careers site.
- **Live SSE:** `GET /api/application-runs/{run_id}/events/stream` replays existing events then polls for new rows while the worker is executing.

## Configuration

Environment variables use the `JOB_BOT_` prefix (see `backend/core/settings.py`), for example:

| Variable | Purpose |
| --- | --- |
| `JOB_BOT_DATABASE_URL` | SQLAlchemy URL (default `postgresql+psycopg://postgres:postgres@localhost:5432/jobbot`) |
| `JOB_BOT_QDRANT_URL` | Qdrant HTTP URL (default `http://localhost:6333`) |
| `JOB_BOT_OPENAI_API_KEY` | OpenAI API key (or set `OPENAI_API_KEY`) |
| `JOB_BOT_PUBLIC_BASE_URL` | Base URL for artifact `download_url` fields (default `http://127.0.0.1:8000`) |
| `JOB_BOT_SERPAPI_API_KEY` | Optional SerpAPI key for intent-driven careers URL discovery (`hybrid` / `search_only` strategies) |
| `JOB_BOT_DISCOVERY_*` (Greenhouse token, Ashby slug, Lever/generic URLs) | **Legacy only:** used when `POST /api/discovery-runs` is sent **without** `intent` (dry-run tests and backward compatibility). Normative discovery uses an `intent` body per `docs/contracts/api/API_CONTRACTS.md` and `docs/milestones/MILESTONE_2_1.md`. |
| `JOB_BOT_DISCOVERY_ENABLE_LEVER` / `JOB_BOT_DISCOVERY_ENABLE_GENERIC_SCRAPER` | Feature flags; generic scraper can be used as fallback during intent resolution |

Local TOML files under `config/` are described in `docs/contracts/config/LOCAL_CONFIG_FORMATS.md`. `portal_accounts` is for **apply** login metadata (`GET /api/portal-accounts/meta`), not discovery board configuration.

## Database migrations

Start Postgres, then from the repo root:

```powershell
alembic -c backend/db/alembic.ini upgrade head
```

## Run the API

```powershell
uvicorn backend.api.main:app --reload --host 127.0.0.1 --port 8000
```

- OpenAPI docs: `http://127.0.0.1:8000/docs`
- Health: `GET /health`
- All contract routes are under `/api/...`

## Layout

| Directory | Role |
| --- | --- |
| `backend/api/` | FastAPI app, routes, envelope helpers |
| `backend/core/` | Settings, embeddings, Qdrant helpers, config loading |
| `backend/db/` | Models, Alembic, session |
| `backend/discovery/` | Connectors, normalization, ranking, pipeline |
| `backend/storage/` | Artifact file layout |
| `backend/runtime/` | Run coordinator, checkpoints, events, worker loop |
| `backend/browser/` | Playwright driver, observer, executor, verifier, overrides |
| `backend/contracts/` | Reserved for shared Pydantic mirrors (optional in M2) |

## Events storage (M2)

Append-only run events are stored in Postgres (`run_events`) for `GET /api/application-runs/{id}/events` and SSE. MongoDB is not required for M2. The runtime worker is the live producer for those rows during M3 execution.
