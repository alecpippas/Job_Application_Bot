# Discovery: Intent Model and Board Resolution

## Purpose

Describe the **target product behavior** for job discovery: one discovery run ingests from **many employers** and **many ATS technologies** without requiring operators to paste per-board tokens (Greenhouse `board_token`, Ashby org slug, etc.) into `.env` or static TOML as the primary configuration model.

## Status

- Current status: `Approved (contract revision — intent-driven discovery)`
- Normative API and persistence details: [API Contracts](../contracts/api/API_CONTRACTS.md), [DB Schema Stubs](../contracts/db/DB_SCHEMA_STUBS.md)

## Non-goals (explicit)

- Guaranteeing 100% automatic resolution for every employer without fallbacks.
- Bypassing `robots.txt`, terms of service, or rate limits.

## Configuration layers (normative)

| Layer | Purpose | Examples |
| --- | --- | --- |
| **Discovery intent** | What to find (roles, geography, companies, limits) | POST `/api/discovery-runs` body, optional persisted presets |
| **Integration secrets** | Programmatic access to search or LLM helpers | Env or `runtime.local.toml` — **not** per-employer board tokens |
| **Application / portal credentials** | Login for **apply** flows | `config/portal_accounts.local.toml` — **not** used to configure discovery board IDs |
| **Resolved boards (runtime)** | Connector parameters discovered during a run | Stored per run in DB — **not** primary config in env |

## Approved resolution strategy (default)

**Hybrid** (recommended baseline):

1. **Target enumeration:** From intent (company names/domains, curated lists, CSV import API, or search API results).
2. **Careers URL discovery:** Search API (e.g. programmable web search, job aggregators), HTTP fetch, link following — subject to robots and rate limits.
3. **ATS fingerprinting:** Parse HTML/JSON-LD, script tags, known URL patterns (`boards.greenhouse.io/...`, Ashby public API hosts, Lever job boards, Workday paths, etc.).
4. **Dynamic connector parameters:** Extract `board_token`, org slug, site IDs from pages or embedded widgets — **no pre-stored token in env** as the source of truth.
5. **Ingestion:** Existing connector modules consume resolved parameters in-process for that run.
6. **Dedupe and identity:** Cross-source fingerprinting; same posting reachable via multiple URLs collapses to one logical job where possible.

Alternatives selectable via intent (`resolution_strategy`):

- `search_only` — lean on external search / aggregators.
- `static_seeds_only` — only user-supplied URLs and company list (no search API); still resolves ATS at fetch time when possible.

## Safety and compliance

- Respect `robots.txt` and per-domain rate limits; surface `DISCOVERY_ROBOTS_DENIED` or pacing errors when blocked.
- Optional allowlist/denylist of domains in intent.
- LLM-assisted classification of pages is allowed; outputs must pass deterministic validation before calling connectors.

## Fallback UX (informative)

If automatic resolution fails for an employer, the system may:

- Record a `manual_task` or pending row for **confirm careers URL once**, stored in **DB**, not env.
- Never require pasting Greenhouse/Ashby tokens into `.env` for normal operation.

## Change Log

- Initial write as part of M2 discovery contract overhaul (intent-driven model).
