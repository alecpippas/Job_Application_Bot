# Backend (Milestone 2)

Python control plane: FastAPI, SQLAlchemy + Alembic (Postgres), Qdrant embeddings, OpenAI embeddings, discovery connectors, local config loading.

## Prerequisites

- Python 3.11+
- Postgres 16 (see `infra/docker-compose.yml`)
- Qdrant (same compose file)
- Optional: `OPENAI_API_KEY` or `JOB_BOT_OPENAI_API_KEY` for embeddings and semantic ranking

## Install

From the repository root:

```powershell
pip install -e .
```

## Configuration

Environment variables use the `JOB_BOT_` prefix (see `backend/core/settings.py`), for example:

| Variable | Purpose |
| --- | --- |
| `JOB_BOT_DATABASE_URL` | SQLAlchemy URL (default `postgresql+psycopg://postgres:postgres@localhost:5432/jobbot`) |
| `JOB_BOT_QDRANT_URL` | Qdrant HTTP URL (default `http://localhost:6333`) |
| `JOB_BOT_OPENAI_API_KEY` | OpenAI API key (or set `OPENAI_API_KEY`) |
| `JOB_BOT_PUBLIC_BASE_URL` | Base URL for artifact `download_url` fields (default `http://127.0.0.1:8000`) |
| `JOB_BOT_DISCOVERY_GREENHOUSE_BOARD_TOKEN` | Greenhouse public board token |
| `JOB_BOT_DISCOVERY_ASHBY_ORG_SLUG` | Ashby public job board slug |
| `JOB_BOT_DISCOVERY_LEVER_COMPANY_PAGE_URL` | Optional Lever careers URL (enable with `JOB_BOT_DISCOVERY_ENABLE_LEVER=true`) |
| `JOB_BOT_DISCOVERY_GENERIC_CAREERS_URL` | Generic static careers page for fallback scraping |

Local TOML files under `config/` are described in `docs/contracts/config/LOCAL_CONFIG_FORMATS.md`. At minimum, discovery-related portal metadata reads expect `config/portal_accounts.local.toml` for `GET /api/portal-accounts/meta` (see contract).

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
| `backend/contracts/` | Reserved for shared Pydantic mirrors (optional in M2) |

## Events storage (M2)

Append-only run events are stored in Postgres (`run_events`) for `GET /api/application-runs/{id}/events` and SSE. MongoDB is not required for M2.
