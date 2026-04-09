# Milestone 2: Backend, Persistence, and Discovery

## Purpose

Implement the Python control plane and data layer so jobs can be discovered, normalized, deduplicated, ranked, and exposed through the approved API contracts. Persist canonical entities in Postgres, embeddings in Qdrant, and wire local config loading. Prepare stable HTTP surfaces for Milestone 3 (runtime) and Milestone 4 (frontend) without implementing browser automation or the full operator UI.

## Contract revision after M2 closeout (discovery)

Milestone 2 was **accepted** against env-driven discovery configuration (see closeout notes below). The **normative contract for new discovery work** is now **intent-driven**: multi-company, multi-ATS, runtime board resolution — documented in [DISCOVERY_INTENT_AND_RESOLUTION.md](../architecture/DISCOVERY_INTENT_AND_RESOLUTION.md) and [MILESTONE_2_1.md](MILESTONE_2_1.md). Implementation should converge to those documents without reopening M2’s approval for the shell already delivered.

| Topic | M2 as delivered (closeout) | Normative target (M2.1) |
| --- | --- | --- |
| Discovery configuration | Scalar env vars per connector (e.g. Greenhouse board token, Ashby slug) | `POST /api/discovery-runs` **intent** + DB snapshots; per-board params in `resolved_boards` / runtime |
| `portal_accounts.local.toml` | Correctly used for portal metadata / login | Unchanged: **apply credentials only**, not discovery board IDs ([LOCAL_CONFIG_FORMATS.md](../contracts/config/LOCAL_CONFIG_FORMATS.md)) |

## Status

- Current status: `Approved (Milestone 2 reconciled baseline)`
- Milestone owner: planner/reviewer agent
- Execution lead: backend/data agent

## Primary Owners

- backend/data agent

## Supporting Roles

- infra/QA agent: local Docker Compose, smoke scripts, contract-style API tests where owned under `infra/` and `tests/`
- planner/reviewer agent: contract drift review if implementation forces a doc change
- browser automation builder agent: read-only integration with shared types only if needed; no ownership of `backend/runtime` or `backend/browser` in M2

## Depends On

- `docs/milestones/MILESTONE_0.md`
- `docs/milestones/MILESTONE_1.md` (approved reconciled baseline)
- `docs/ownership/FILE_OWNERSHIP.md`
- `.cursor/plans/job-bot-architecture_f4c9bbe7.plan.md`

## Authoritative Documents

Treat these as normative unless an explicit contract-update milestone is opened:

- `docs/contracts/CONVENTIONS.md`
- `docs/contracts/db/DB_SCHEMA_STUBS.md`
- `docs/contracts/api/API_CONTRACTS.md`
- `docs/contracts/errors/ERROR_CODES.md`
- `docs/contracts/config/LOCAL_CONFIG_FORMATS.md`
- `docs/architecture/DISCOVERY_INTENT_AND_RESOLUTION.md` and `docs/milestones/MILESTONE_2_1.md` — **discovery configuration model** after the M2.1 contract revision (supersedes env-scalar discovery as the normative target for new work).

Informative for M2 (runtime consumes in M3; still align names and enums):

- `docs/contracts/runtime/RUNTIME_CONTRACTS.md`
- `docs/contracts/runtime/APPLICATION_STATE_MACHINE.md`
- `docs/contracts/events/EVENT_SCHEMAS.md`

## Implementation Targets (Owned Directories)

Primary code under:

- `backend/api/` — FastAPI app, routers, dependency injection, envelope helpers
- `backend/core/` — settings, OpenAI client wrapper, Qdrant client, request IDs, shared exceptions
- `backend/db/` — SQLAlchemy models, Alembic migrations, session factory, repositories
- `backend/storage/` — artifact paths, local file layout for raw payloads and uploads
- `backend/discovery/` — connectors, normalization, dedupe, ranking, embedding pipeline
- `backend/contracts/` — optional Pydantic models mirroring API contracts (preferred over ad hoc dicts)

Out of scope for M2 code ownership:

- `backend/runtime/` and `backend/browser/` (Milestone 3)
- `frontend/` (Milestone 4)

## Deliverables

### Application shell and API

- Runnable FastAPI app (e.g. Uvicorn) with `/api` routing and global middleware for `request_id` / envelope consistency.
- Success and error responses conforming to `API_CONTRACTS.md` (including pagination shape for list endpoints and `422` `details` where applicable).
- Endpoints implemented per approved contract, grouped at minimum:

  - Profile and job preferences (`GET`/`PATCH` profile, `GET`/`PATCH` job-preferences)
  - Portal accounts metadata (`GET /api/portal-accounts/meta`) from local config + `portal_accounts_meta` where applicable
  - Applicant materials: resumes (list, upload, select-version), cover letters, answer bank (including `GET` by id where specified)
  - Discovery: `POST /api/discovery-runs`, `GET /api/discovery-runs/{id}`, `GET /api/jobs` with filters, `POST /api/jobs/{job_id}/queue`
  - Applications: `GET /api/applications`, `GET /api/applications/{application_id}`
  - Application runs: start, pause, resume, cancel, list, get by id (persist state; no Playwright worker required yet)
  - Manual tasks: list, get, resolve (persist transitions; runtime may no-op until M3)
  - Events: replay `GET .../events` with cursor semantics; SSE stream may return minimal compliant projections or documented stub if blocked—prefer full shape from `EVENT_SCHEMAS.md`
  - Artifacts: `GET /api/artifacts/{artifact_id}` metadata + signed/local `download_url` pattern

### Persistence

- Alembic migrations matching `DB_SCHEMA_STUBS.md` (tables, prefixes, FKs, status enums).
- Repository or service layer for: jobs, job sources, job rankings, discovery runs, applications, application runs, manual tasks, profile, preferences, resumes, resume versions, answer bank, cover letters, portal metadata.
- `discovery_runs` row lifecycle: create on `POST`, update counts/phase/status during ingestion, terminal states on completion or failure.

### Discovery pipeline

- Connectors (order of priority): Greenhouse public board API, Ashby posting API, Lever-style ingestion (HTTP + HTML parse as contract allows), generic careers-page scraper fallback for static HTML.
- Normalization to canonical job shape aligned with DB stubs and API `Job` resource.
- Deduplication: fingerprint + source identity; optional embedding-assisted near-duplicate policy documented in code or short `docs/architecture/` note.
- Ranking: hybrid scoring (title, semantic, location, remote, recency, penalties) persisting `job_rankings` per profile context.
- OpenAI embeddings for job descriptions (and preference/title vectors as needed); upsert into Qdrant collections named consistently with stubs (`job_embeddings`, etc.).

### Config and secrets

- Load `config/*.local.toml` per `LOCAL_CONFIG_FORMATS.md`; map validation failures to `CONFIG_*` error codes in API responses where applicable.
- Do not return raw secrets or filesystem paths to credential files from any endpoint.

### Local operations

- Document in `backend/README.md` or `infra/README.md`: how to run API, apply migrations, and start dependencies (Postgres, Qdrant, MongoDB if used for events in M2 or deferred with explicit note).

## Out of Scope

- Playwright-based application execution, observe/reason/act loop, CAPTCHA, portal login automation (`backend/runtime`, `backend/browser`).
- React operator dashboard (`frontend/`).
- Full live SSE event production from a real worker (may stub with heartbeat or empty stream only if explicitly documented in milestone closeout and replaced in M3).
- Production deployment, auth for the local dashboard, multi-tenant isolation.
- Machine-readable OpenAPI-as-contract CI gate (deferred from M1).
- Outreach, adaptive learning, broad ATS coverage beyond the listed connectors.

## Acceptance Criteria

- `alembic upgrade head` (or documented equivalent) creates schema consistent with `DB_SCHEMA_STUBS.md`.
- `POST /api/discovery-runs` followed by polling `GET /api/discovery-runs/{id}` shows progress fields until `completed` or `failed`.
- After a successful discovery run, `GET /api/jobs` returns paginated items with `ranking` summary populated per API resource shapes.
- Jobs are deduplicated and re-ingestion does not create unbounded duplicates for the same logical posting (per fingerprint/source rules).
- Qdrant contains embeddings for ingested jobs retrievable by the same IDs or documented mapping.
- Profile, preferences, resumes, answer bank, and cover letter endpoints persist and return data through the standard envelope.
- `POST /api/jobs/{job_id}/queue` creates an `application` row; `POST /api/application-runs/start` creates an `application_run` in `queued` (or documented initial state) with required fields from `RUNTIME_CONTRACTS` / API alignment.
- All implemented endpoints return only declared error codes from `ERROR_CODES.md` for failure paths.
- No secrets leak in JSON responses or logs for happy-path and representative error paths.

## Handoff to Milestone 3

- Runtime agent consumes: `application_runs`, checkpoints, `manual_tasks`, portal session refs, artifact storage layout.
- API contracts for run control and events should be implemented enough that M3 can attach a worker without renaming routes.
- Document any intentional temporary stubs (SSE, empty replay) in this file’s closeout section before M2 is marked approved.

## Milestone 2 implementation closeout (backend/data)

### Append-only events (Mongo vs Postgres)

- **Decision:** Run events for replay and SSE are stored in **Postgres** (`run_events` table). MongoDB is **not** required for M2.
- **Mapping:** Qdrant point IDs are **UUIDv5** strings derived from canonical `job_id` (and `pref:{profile_id}` for preference vectors); see `backend/core/qdrant_store.py`.

### SSE without a Playwright worker

- **Behavior:** `GET /api/application-runs/{run_id}/events/stream` sends `retry: 3000`, replays persisted events as `event: run_event`, then a comment heartbeat. M3 may attach a live producer without changing the route shape.

### Discovery scope (historical — pre–M2.1 contract)

- **Greenhouse / Ashby** ran when `JOB_BOT_DISCOVERY_GREENHOUSE_BOARD_TOKEN` / `JOB_BOT_DISCOVERY_ASHBY_ORG_SLUG` were set.
- **Lever** and **generic** scrapers were gated by `JOB_BOT_DISCOVERY_ENABLE_LEVER` (default off) and `JOB_BOT_DISCOVERY_ENABLE_GENERIC_SCRAPER` (default on), per variance risk in this milestone doc.
- **Superseded by** [MILESTONE_2_1.md](MILESTONE_2_1.md) for the intent-driven discovery model; retain this bullet as a record of the shipped M2 baseline only.

### Config

- `GET /api/portal-accounts/meta` parses `config/portal_accounts.local.toml` per `LOCAL_CONFIG_FORMATS.md`. Templates in `config/*.example.toml` match that contract.

## Risks and Open Questions

- MongoDB for append-only events: **deferred**; Postgres-only path chosen (see closeout above).
- SSE without a worker: **minimal compliant replay** implemented (see closeout above).
- Lever and generic scrapers are higher variance; scope may narrow to Greenhouse + Ashby first with others behind feature flags.
- Rate limits and cooldowns: enforce minimal `RATE_LIMIT_*` behavior or document as M5 if only discovery is throttled lightly in M2.

## Planner / Reviewer Reconciliation and Acceptance (M2 closeout)

### Verdict

Milestone 2 is **accepted as complete** against this document’s deliverables and acceptance criteria, subject to operators running **Postgres + migrations** (and Qdrant/OpenAI where discovery/embeddings are exercised). Automated contract tests in `tests/test_api_contracts_m2.py` **require a live Postgres**; they skip otherwise.

### Evidence reviewed

- **API surface:** `backend/api/routes.py` implements all contract route groups (profile, preferences, portal meta, resumes, cover letters, answer bank, discovery, jobs, applications, application runs, manual tasks, events replay + SSE, artifacts). An additional **`GET /api/artifacts/{artifact_id}/download`** supports the documented `download_url` pattern; treat as an additive implementation detail.
- **Persistence:** `backend/db/models.py` and `backend/db/migrations/versions/20260407_0001_initial_schema.py` align with `DB_SCHEMA_STUBS.md` (including `discovery_runs`, `run_events`, domain tables).
- **Discovery / ranking / Qdrant:** `backend/discovery/` and `backend/core/qdrant_store.py`, `embeddings.py` implement the M2 pipeline; feature flags and env-driven connectors match the milestone closeout section.
- **Config:** `backend/core/config_loader.py` and portal meta route align with `LOCAL_CONFIG_FORMATS.md`.
- **Operator docs:** `backend/README.md` and `infra/README.md` document run, compose, migrations, smoke, and Postgres-only events.
- **QA artifacts:** `tests/test_api_contracts_m2.py`, `tests/conftest.py`, `infra/smoke_m2.py` support envelope and error-code checks.

### Contract vs implementation notes (resolved or deferred)

| Topic | Resolution |
| --- | --- |
| Events in Mongo vs Postgres | **Resolved:** append-only events in Postgres `run_events`; no Mongo requirement for M2. |
| SSE without Playwright | **Resolved:** replay + heartbeat per closeout; route shape stable for M3. |
| Replay `cursor` semantics | **Accepted for M2:** implementation uses an **opaque offset** into the ordered event list for the run. **Deferred:** migrate to **keyset / `event_id`-based** cursors if concurrent inserts or very large streams require it (M3/M5). |
| `event_id` in API vs DB | **Resolved:** API exposes `event_id` mapped from `RunEvent.id` (stable `evt_`-prefixed IDs per `backend/core/ids.py` usage in writers). |
| Artifact download | **Additive:** `GET /api/artifacts/{id}/download` not listed in `API_CONTRACTS.md`; does not conflict with `GET /api/artifacts/{id}` metadata contract. Optional doc line in M3 or a small contract appendix. |

### Verification command (local)

1. `docker compose -f infra/docker-compose.yml up -d`
2. `pip install -e .` (repo root)
3. `alembic -c backend/db/alembic.ini upgrade head`
4. `uvicorn backend.api.main:app --host 127.0.0.1 --port 8000`
5. `python -m pytest tests/test_api_contracts_m2.py -q`
6. Optional: `python infra/smoke_m2.py` (or `--skip-discovery` / `--allow-missing-discovery-sources` per env)

### Approved deferred follow-ups (post-M2)

- Keyset or `event_id`-stable replay cursors for large or concurrent event streams.
- Expand contract tests to cover SSE line format, run start/pause transitions, and Qdrant point round-trip (requires fixtures or mocks).
- Document `GET /api/artifacts/{id}/download` in `API_CONTRACTS.md` if you want strict doc/parity.
- CI job: Postgres service + pytest on PR (infra/QA).
- Broader `RATE_LIMIT_*` enforcement beyond discovery cooldown (per M5).

## Next Milestone

- [Milestone 3: Browser automation runtime](MILESTONE_3.md)
- [Milestone 4: Local frontend and operator UX](MILESTONE_4.md)

## Change Log

- Milestone 2 document drafted by planner/reviewer agent to kick off backend, persistence, and discovery work.
- Backend/data agent implemented FastAPI, persistence, discovery, tests, and smoke; closeout notes appended.
- Planner/reviewer agent completed reconciliation and acceptance pass; status set to approved baseline.
- Added **contract revision** summary and pointer to [MILESTONE_2_1.md](MILESTONE_2_1.md) after discovery configuration model was overhauled (intent-driven discovery).
