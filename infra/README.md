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
