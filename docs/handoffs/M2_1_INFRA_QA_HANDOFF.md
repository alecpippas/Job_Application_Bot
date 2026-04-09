# Handoff: M2.1 intent-driven discovery (infra / QA)

**Audience:** Infra and QA agents (CI, environments, migrations, contract/regression checks).  
**Scope:** Backend changes delivered for Milestone 2.1 — intent-first discovery, persistence for targets/boards, optional SerpAPI, legacy discovery path preserved.  
**Normative product/contract refs:** `docs/milestones/MILESTONE_2_1.md`, `docs/contracts/api/API_CONTRACTS.md`, `docs/contracts/db/DB_SCHEMA_STUBS.md`, `docs/contracts/errors/ERROR_CODES.md`, `docs/architecture/DISCOVERY_INTENT_AND_RESOLUTION.md`.

---

## 1. Database (required)

- **New Alembic revision:** `20260408_m21` → file `backend/db/migrations/versions/20260408_m21_intent_discovery.py`.
- **Upgrades `discovery_runs`** with: `sub_phase`, `resolution_strategy`, `intent_snapshot_json`, `companies_targeted`, `companies_resolved`, `boards_resolved`, `companies_failed`, `robots_denied_count`.
- **New tables:** `discovery_targets`, `resolved_boards` (FKs to `discovery_runs`; `resolved_boards.discovery_target_id` nullable, `ON DELETE SET NULL`).

**Infra action:** Ensure every deployed/staging/test Postgres used by the API runs `alembic upgrade head` (or your pipeline equivalent) **before** starting the app. Contract tests and the API assume these columns/tables exist; without migration you will see errors such as `relation "profiles" does not exist` (no schema) or undefined column errors (partial migration).

**Chain:** `20260407_0001_initial_schema` → `20260408_m21`.

---

## 2. Environment / secrets

- **New optional setting:** `JOB_BOT_SERPAPI_API_KEY` — enables keyword-only target expansion and search-assisted careers URL resolution. Documented in `.env.example`. Not required for legacy `POST /api/discovery-runs` without `intent`, or for intent runs that only supply explicit `target_companies` with resolvable domains/hints (subject to resolver behavior).
- **Legacy discovery env vars** (`JOB_BOT_DISCOVERY_GREENHOUSE_BOARD_TOKEN`, etc.) remain valid for **deprecated** body shape (`sources` / `max_jobs` only, no `intent`). They are **not** the primary configuration model for new clients.

---

## 3. API behavior (QA focus)

| Area | Expected behavior |
| --- | --- |
| **Preferred POST body** | `intent` (+ optional `dry_run`). Snapshot stored on run as `intent_snapshot_json`; `GET` exposes it as **`intent_summary`**. |
| **Legacy POST body** | `sources`, `max_jobs`, `dry_run` without `intent` → existing env-based connector path. |
| **Validation** | Invalid `intent` → **422**, code **`DISCOVERY_INTENT_INVALID`** (see `ERROR_CODES.md`). |
| **GET discovery run** | Extended fields: `sub_phase`, `resolution_strategy`, `intent_summary`, `companies_targeted`, `companies_resolved`, `boards_resolved`, `companies_failed`, `robots_denied_count`, plus existing job counters and `source_count`. |
| **Cooldown** | Unchanged: `RATE_LIMIT_DISCOVERY_COOLDOWN` / 429 when cooldown active. |

**Note:** Intent runs perform real HTTP (and optionally SerpAPI). QA should prefer **stubs/mocks** in automated tests for deterministic CI; integration tests may need network allowlists or dedicated fixtures.

---

## 4. Tests

- **File:** `tests/test_api_contracts_m2.py`
  - **`test_post_discovery_invalid_intent_422`** — asserts `DISCOVERY_INTENT_INVALID` for incomplete / invalid intent (M2.1).
  - **`test_post_discovery_202_envelope`** — **legacy** path (`dry_run` only, no `intent`); monkeypatches `collect_normalized_jobs`; GET must include M2.1 fields (`intent_summary`, counters, `sub_phase`, `resolution_strategy`, `robots_denied_count`, etc.) even when `intent_summary` is null.
- **Prerequisite:** Postgres reachable and **migrations applied** through **`20260408_m21`** (see `tests/conftest.py`: skips if DB unavailable).

**Suggested QA additions (not yet mandatory in repo):**

- Intent-path dry run with mocked `expand_targets_for_intent` / `resolve_target_to_boards` / `collect_normalized_jobs_for_boards` for deterministic CI (legacy test does not exercise `_run_intent_discovery`).
- Migration smoke: upgrade from `20260407_0001` → head on empty DB.

---

## 4b. Smoke script (`infra/smoke_m2.py`)

- **Default (`--discovery-kind legacy`)** — `POST` uses deprecated **env-scoped** connector shape (`max_jobs`, no `intent`). Matches older operator docs; still valid during deprecation window.
- **`--discovery-kind intent`** — sends a **minimal valid intent** (`static_seeds_only`, single `target_companies` entry with `domain`) plus optional **`--intent-dry-run`**. Still performs real HTTP for resolution/fetch until the pipeline short-circuits; use **`--allow-missing-discovery-sources`** in CI when no boards resolve (exit **2** on `DISCOVERY_SOURCE_UNAVAILABLE` only).
- **Normative references** in script docstring: `MILESTONE_2_1.md`, `DISCOVERY_INTENT_AND_RESOLUTION.md`.
- **Infra README:** `infra/README.md` — flags documented next to compose/migrations.

---

## 5. Operational / safety notes

- Resolver respects **robots.txt** (best effort); failures map to run-level / target error semantics per implementation (`DISCOVERY_ROBOTS_DENIED`, etc. in `ERROR_CODES.md`).
- **`allow_domains` / `deny_domains`** on intent are enforced in the resolver (deny wins on overlap).

---

## 6. Key implementation files (for debugging)

| Concern | Location |
| --- | --- |
| POST/GET discovery | `backend/api/routes.py` |
| Pipeline (intent vs legacy) | `backend/discovery/pipeline.py` |
| Intent models | `backend/discovery/intent_schema.py` |
| Resolution + Serp | `backend/discovery/resolver.py`, `backend/discovery/search_serp.py` |
| ORM | `backend/db/models.py` |
| Settings | `backend/core/settings.py` |

---

## 7. Out of scope (this delivery)

- Full production-scale crawling, guaranteed resolution for all employers, or apply-time portal changes (still `portal_accounts`).

---

## Change log

- **2026-04-08:** Initial handoff for M2.1 backend implementation (intent-driven discovery, migration `20260408_m21`, SerpAPI setting, contract test updates).
- **2026-04-08:** Infra/QA pass: smoke script `legacy` vs `intent` modes, M2.1-aligned failure hints, contract test assertions for full GET discovery-run field set; handoff section **4b** added.
