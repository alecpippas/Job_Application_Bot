# Milestone 2.1: Intent-driven discovery (contract alignment)

## Purpose

Close the gap between **Milestone 2 as delivered** (env-scalar connector configuration for discovery) and the **product goal**: a single discovery run ingests from **many companies** and **many ATS types**, resolving board endpoints **at runtime** without per-board tokens in `.env` or checked-in TOML as the primary configuration model.

This milestone is primarily a **contract and documentation approval** milestone; backend implementation may trail in the same phase or a follow-up execution pass.

## Status

- Current status: `Approved (contract revision — intent-driven discovery)`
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

## Change log

- Initial milestone definition as part of M2 discovery contract overhaul.
