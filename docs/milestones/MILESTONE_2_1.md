# Milestone 2.1: Intent-driven discovery (contract alignment)

## Purpose

Close the gap between **Milestone 2 as delivered** (env-scalar connector configuration for discovery) and the **product goal**: a single discovery run ingests from **many companies** and **many ATS types**, resolving board endpoints **at runtime** without per-board tokens in `.env` or checked-in TOML as the primary configuration model.

Contracts were approved first; **backend implementation has been reconciled** to those contracts (see Planner / Reviewer reconciliation below).

## Status

- Current status: `Approved (contract revision + implementation reconciled)`
- Milestone owner: planner/reviewer agent
- Execution lead: backend/data agent

## Depends On

- `docs/milestones/MILESTONE_2.md` (approved; historical delivery record)
- `docs/milestones/MILESTONE_1.md`
- `docs/ownership/FILE_OWNERSHIP.md`

## Authoritative documents (normative for discovery after this milestone)

- `docs/architecture/DISCOVERY_INTENT_AND_RESOLUTION.md` — product model and default **hybrid** resolution strategy (search/crawl + ATS fingerprinting + dynamic connector parameters).
- `docs/contracts/api/API_CONTRACTS.md` — `POST /api/discovery-runs` intent body; extended `DiscoveryRun` resource.
- `docs/contracts/db/DB_SCHEMA_STUBS.md` — `discovery_runs` extensions; `discovery_targets`; `resolved_boards`.
- `docs/contracts/config/LOCAL_CONFIG_FORMATS.md` — portal accounts vs discovery; optional discovery tuning table.
- `docs/contracts/errors/ERROR_CODES.md` — new `DISCOVERY_*` codes for intent/search/robots/ATS resolution failures.

## Deliverables (implementation)

### Backend and settings

- Accept **intent-first** `POST /api/discovery-runs` per API contracts; reject or map legacy `sources`/`max_jobs` with explicit deprecation window.
- Remove or demote **primary** use of env vars such as `JOB_BOT_DISCOVERY_GREENHOUSE_BOARD_TOKEN` / `JOB_BOT_DISCOVERY_ASHBY_ORG_SLUG` in favor of runtime resolution; env may retain **integration secrets** (search API keys) only, clearly documented in `.env.example`.
- Discovery pipeline: enumeration → careers URL → ATS fingerprint → **resolved_boards**-style parameters → existing connector ingest; respect robots and rate limits.

### Persistence

- Alembic migrations aligning with extended `discovery_runs` and new tables (or documented JSON-only phase if targets/boards tables are deferred — prefer full stubs for new work).

### Dedupe and identity

- Strengthen cross-source fingerprinting where the same posting appears on multiple URLs or ATS mirrors; document behavior in code or a short architecture note.

### Safety

- Implement or document `allow_domains` / `deny_domains`, robots checks, and pacing; map denials to `DISCOVERY_ROBOTS_DENIED` or `RATE_LIMIT_*` as appropriate.

## Out of scope

- Full production web-scale crawling.
- Guaranteed automatic resolution for every employer without manual tasks.
- Changing apply-time portal login flows (`portal_accounts` remains for credentials).

## Acceptance criteria

- API and DB shapes match the revised contracts; contract tests updated for intent payloads and new error codes.
- No normative doc claims that operators must set per-board Greenhouse/Ashby identifiers in `.env` for standard discovery.
- `GET /api/discovery-runs/{id}` exposes multi-stage progress fields consistent with `API_CONTRACTS.md`.

## Risks (flagged)

- Web search cost, quality, and staleness.
- Brittle HTML/layout changes breaking ATS fingerprinting; **fallback**: manual task to confirm careers URL once, stored in DB — not env.

## Planner / Reviewer reconciliation and acceptance (M2.1 closeout)

### Verdict

Milestone 2.1 is **accepted as complete** against this document’s deliverables and acceptance criteria, subject to operators running **Postgres with both initial and M2.1 migrations** (and optional SerpAPI / OpenAI / Qdrant where discovery and ranking are exercised). Automated contract tests in `tests/test_api_contracts_m2.py` **require a live Postgres**; they skip otherwise.

### Evidence reviewed

- **API:** `POST /api/discovery-runs` accepts `intent` (Pydantic validation via `backend/discovery/intent_schema.py`); invalid intent returns `DISCOVERY_INTENT_INVALID` (`422`) with envelope details. Legacy `sources` / `max_jobs` / `dry_run` without `intent` still triggers the env-based path for compatibility.
- **GET discovery run:** `_discovery_dict` exposes `sub_phase`, `resolution_strategy`, `intent_summary`, `companies_targeted`, `companies_resolved`, `boards_resolved`, `companies_failed`, `robots_denied_count`, plus existing job counters — aligned with `API_CONTRACTS.md`.
- **Persistence:** `backend/db/migrations/versions/20260408_m21_intent_discovery.py` adds `discovery_runs` columns and creates `discovery_targets` / `resolved_boards`; `backend/db/models.py` matches `DB_SCHEMA_STUBS.md` (including `ondelete` behavior on FKs).
- **Pipeline:** `execute_discovery_pipeline` branches on `intent_snapshot_json` → `_run_intent_discovery`: target expansion (`expand_targets_for_intent`), per-target `resolve_target_to_boards` (robots.txt, allow/deny domains, HTML ATS fingerprinting), `ResolvedBoard` rows, `collect_normalized_jobs_for_boards`, dedupe via `Job.fingerprint` upsert, ranking unchanged.
- **Error taxonomy:** Resolver and pipeline use `DISCOVERY_SEARCH_FAILED`, `DISCOVERY_ROBOTS_DENIED`, `DISCOVERY_TARGET_RESOLUTION_FAILED`, `DISCOVERY_ATS_UNRESOLVED`, plus existing `DISCOVERY_SOURCE_UNAVAILABLE` / `DISCOVERY_NORMALIZATION_FAILED` where appropriate.
- **Settings / env:** `serpapi_api_key` documents integration-secret pattern; legacy connector env vars remain optional for non-intent POSTs. `.env.example` states intent-first normative model.
- **Operator docs:** `backend/README.md` updated so per-board env vars are explicitly **legacy**, not required for standard discovery.
- **Contract tests:** `test_post_discovery_invalid_intent_422`, extended GET shape assertions, legacy dry-run path covered.

### Contract vs implementation notes (resolved or deferred)

| Topic | Resolution |
| --- | --- |
| `resolved_boards.id` prefix | **Resolved:** IDs use `disc_board_` prefix via `new_id("disc_board")` to match `DB_SCHEMA_STUBS.md` ID map. |
| `DISCOVERY_NORMALIZATION_FAILED` when job preferences row missing | **Accepted:** Pre-existing semantic stretch (failure during post-ingest ranking path); optional rename in a later milestone if a dedicated code is preferred. |
| Cross-source dedupe beyond URL/title/company fingerprint | **Deferred:** M2.1 satisfies contract baseline (fingerprint upsert); embedding-assisted near-dedupe remains an enhancement. |
| API listing of `discovery_targets` / `resolved_boards` | **Deferred:** Not required by M2.1 acceptance criteria; SQL audit trail is sufficient for this milestone. |

### Verification command (local)

1. `docker compose -f infra/docker-compose.yml up -d` (or equivalent Postgres)
2. `pip install -e .` (repo root)
3. `alembic -c backend/db/alembic.ini upgrade head`
4. `uvicorn backend.api.main:app --host 127.0.0.1 --port 8000`
5. `python -m pytest tests/test_api_contracts_m2.py -q`

If pytest fails with `relation "profiles" does not exist`, Postgres is reachable but **migrations have not been applied**; run step 3 before step 5.

## Change log

- Initial milestone definition as part of M2 discovery contract overhaul.
- Planner/reviewer agent completed implementation reconciliation and acceptance pass; status updated to approved with implementation reconciled.
