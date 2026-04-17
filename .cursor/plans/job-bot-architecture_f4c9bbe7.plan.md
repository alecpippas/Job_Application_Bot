---
name: job-bot-architecture
overview: Define a Python-first, local-only, multi-agent build plan for an automated job application system with clear ownership boundaries, authoritative contracts, and milestone-based delivery.
todos:
  - id: milestone-0
    content: Establish repo skeleton, ownership model, and authoritative docs layout.
    status: completed
  - id: milestone-1
    content: Define contracts, database schema stubs, event schemas, and local config formats.
    status: completed
  - id: milestone-2
    content: Build backend services, persistence, and job discovery pipeline.
    status: completed
  - id: milestone-2-1
    content: Implement intent-driven discovery per MILESTONE_2_1 (runtime board resolution, DB shapes, settings migration).
    status: completed
  - id: milestone-3
    content: Build the browser automation runtime and application state machine.
    status: completed
  - id: milestone-4
    content: Build the local frontend and human-in-the-loop operator flows.
    status: completed
  - id: milestone-5
    content: Add observability, QA hardening, recovery flows, and release rules.
    status: completed
  - id: milestone-6
    content: Add outreach, adaptive learning, and broader portal coverage.
    status: pending
isProject: false
---

# Multi-Agent Build Plan for a Local Job Application System

This plan is written for a **Python-first, local-only system**. The backend should expose simple HTTP endpoints, persist state locally, and route work to internal agent/runtime modules. JavaScript is used only where it is the best fit for the local operator UI.

## Architecture Direction

- Backend and agent runtime: Python.
- Frontend: React + TypeScript for the local dashboard only.
- LLM and vision: OpenAI API via a thin internal client layer.
- Sensitive portal credentials: local config files only, excluded from version control, with OS-level file permissions and optional later migration to keyring storage.
- No external auth product for the app itself. This is a single-user local operator tool.
- Workflow durability: application runs are persisted in Postgres and the event store; the runtime resumes from saved state instead of relying on an external orchestration platform.

## Proposed Repo Layout

- `[backend/api](backend/api)` : FastAPI routes, request/response models, SSE or WebSocket streaming endpoints.
- `[backend/core](backend/core)` : settings, OpenAI client, shared services, retry policy, rate limiting, utility modules.
- `[backend/db](backend/db)` : SQLAlchemy models, migrations, repositories, seed scripts.
- `[backend/contracts](backend/contracts)` : authoritative Python contract models for API shapes, runtime objects, events, and error codes.
- `[backend/discovery](backend/discovery)` : ATS connectors, scrapers, normalization, dedupe, ranking.
- `[backend/runtime](backend/runtime)` : application run state machine, checkpoints, planner, recovery logic.
- `[backend/browser](backend/browser)` : Playwright Python driver, observers, action executor, upload helpers, site overrides.
- `[backend/storage](backend/storage)` : file/blob persistence, artifact paths, screenshot and DOM snapshot handling.
- `[frontend](frontend)` : React app for profile setup, queue management, live logs, and manual intervention.
- `[tests](tests)` : integration, browser, contract, and recovery tests.
- `[infra](infra)` : Docker Compose, local dev scripts, environment samples, backup/restore scripts.
- `[config](config)` : local-only user profile samples and portal credential templates.
- `[docs](docs)` : architecture, ownership, milestones, contracts, runtime rules, and QA docs.
- `[.cursor/rules](.cursor/rules)` : agent rules to be authored later.
- `[.cursor/skills](.cursor/skills)` : skills/hooks to be authored later.

## System Architecture Diagram

```mermaid
flowchart LR
  User[User] --> Web[LocalReactUI]
  Web --> Api[FastAPIControlPlane]
  Api --> Pg[Postgres]
  Api --> Vec[Qdrant]
  Api --> Event[MongoEventStore]
  Api --> Blob[LocalArtifactStore]
  Api --> Runtime[PythonRunCoordinator]
  Runtime --> Discovery[DiscoveryEngine]
  Runtime --> Apply[ApplicationStateMachine]
  Discovery --> Conn[ATSAndScraperConnectors]
  Apply --> Browser[PlaywrightPythonWorker]
  Browser --> Portals[JobPortals]
  Apply --> Llm[OpenAIClient]
  Runtime --> Event
  Runtime --> Pg
  Runtime --> Vec
  Api --> Stream[LiveStatusStream]
  Stream --> Web
```

### Architecture Description In Text

- The local React app is the operator console for inputs, approvals, overrides, and live execution visibility.
- FastAPI is the control plane. It serves CRUD endpoints, search endpoints, run-control endpoints, and live event streams.
- The Python run coordinator dispatches discovery jobs and application runs into background worker processes and persists every state transition.
- The browser worker uses Playwright Python to observe pages, execute actions, and save screenshots, DOM reductions, and traces.
- Postgres stores canonical entities and state snapshots. Qdrant stores embeddings for jobs, resumes, and reusable answers. MongoDB stores append-only run events and decision logs. Artifacts live on the local filesystem or MinIO.
- OpenAI is used through one internal client with strict structured outputs and cost-aware model selection.

## Agent Ownership Model

This plan is meant to coordinate multiple implementation agents. Detailed ownership will live later in `[docs/ownership/FILE_OWNERSHIP.md](docs/ownership/FILE_OWNERSHIP.md)`, but the high-level boundaries should be fixed now.

### Planner / Reviewer Agent

- Owns `[docs/architecture](docs/architecture)`, `[docs/milestones](docs/milestones)`, `[docs/ownership](docs/ownership)`, `[docs/contracts](docs/contracts)`, and `[.cursor/plans](.cursor/plans)` if present in the workspace later.
- May read all code.
- Should not directly rewrite feature-owned code directories except when explicitly acting as reviewer/fixer after acceptance failures.
- Approves changes to shared contracts, state machine definitions, and rules.

### Backend / Data Agent

- Owns `[backend/api](backend/api)`, `[backend/core](backend/core)`, `[backend/db](backend/db)`, `[backend/storage](backend/storage)`, and the backend side of `[backend/contracts](backend/contracts)`.
- May read frontend API consumers and runtime contracts.
- Should not rewrite `[frontend](frontend)` except generated client types or shared interface bindings agreed in contracts.

### Browser Automation Builder Agent

- Owns `[backend/runtime](backend/runtime)`, `[backend/browser](backend/browser)`, site overrides, and runtime-side contract implementations.
- May read backend data access interfaces and frontend log views.
- Should not rewrite SQL schema or frontend feature code except via contract-approved changes.

### Frontend Agent

- Owns `[frontend](frontend)`.
- May read `[backend/contracts](backend/contracts)` and generated API/interface files.
- Should not rewrite backend logic or runtime behavior.

### Infra / QA Agent

- Owns `[infra](infra)`, `[tests](tests)`, local launch scripts, smoke tests, fixtures, and QA docs.
- May read all code and add tests around public interfaces.
- Should not change authoritative contracts without planner approval.

### Shared Interface Files

- All agents may read files under `[backend/contracts](backend/contracts)` and the docs listed in the authoritative docs section.
- Contract files, schema stubs, state machine docs, and error taxonomy docs are interface files first and implementation files second.
- Feature agents may implement against those files but should not rewrite them unilaterally once Milestone 1 is accepted.
- Any proposed rewrite to shared interface files should go through the planner/reviewer agent or an explicit contract-update milestone.

## Authoritative Docs To Create Later

These files should become the shared source of truth for the agent build process. They are referenced here now so future agents can target stable destinations.

- File ownership doc: `[docs/ownership/FILE_OWNERSHIP.md](docs/ownership/FILE_OWNERSHIP.md)`
- Build-agent contracts index: `[docs/contracts/README.md](docs/contracts/README.md)`
- DB schema stubs: `[docs/contracts/db/DB_SCHEMA_STUBS.md](docs/contracts/db/DB_SCHEMA_STUBS.md)`
- API contracts: `[docs/contracts/api/API_CONTRACTS.md](docs/contracts/api/API_CONTRACTS.md)`
- Runtime agent contracts: `[docs/contracts/runtime/RUNTIME_CONTRACTS.md](docs/contracts/runtime/RUNTIME_CONTRACTS.md)`
- Event and log schemas: `[docs/contracts/events/EVENT_SCHEMAS.md](docs/contracts/events/EVENT_SCHEMAS.md)`
- Application state machine states: `[docs/contracts/runtime/APPLICATION_STATE_MACHINE.md](docs/contracts/runtime/APPLICATION_STATE_MACHINE.md)`
- Error code taxonomy: `[docs/contracts/errors/ERROR_CODES.md](docs/contracts/errors/ERROR_CODES.md)`
- Local config file formats: `[docs/contracts/config/LOCAL_CONFIG_FORMATS.md](docs/contracts/config/LOCAL_CONFIG_FORMATS.md)`
- Runtime rules index: `[.cursor/rules/README.md](.cursor/rules/README.md)`
- Skills and hooks index: `[docs/agent-runtime/SKILLS_AND_HOOKS.md](docs/agent-runtime/SKILLS_AND_HOOKS.md)`

## Dependency Order

The build should follow this dependency chain:

1. Milestone 0 defines repo layout, ownership, and doc destinations.
2. Milestone 1 defines contracts and schema stubs.
3. Milestone 2 builds storage, API surfaces, and discovery around those contracts.
4. Milestone 3 builds runtime automation against the same contracts and state machine.
5. Milestone 4 builds the frontend against stable API and event contracts.
6. Milestone 5 hardens recovery, observability, and QA across the integrated system.
7. Milestone 6 extends into outreach and adaptive learning without breaking the core contracts.

No milestone should rewrite prior authoritative contract docs without an explicit planner/reviewer pass.

## Milestones

### Milestone 0: Structure and Governance

- Primary owners: planner/reviewer agent, infra/QA agent.
- Depends on: none.
- Delivers:
- initial repo layout and directory plan.
- ownership boundaries for each agent.
- placeholder doc index for contracts, rules, and skills/hooks.
- local config strategy for credentials and profile data.
- Acceptance criteria:
- the repo layout is fixed enough that specialized agents can work in parallel.
- every major directory has a clear owner.
- the future authoritative docs have target file paths and intended scope.

### Milestone 1: Contracts and Data Foundations

- Primary owners: planner/reviewer agent, backend/data agent, browser automation builder agent.
- Depends on: Milestone 0.
- Delivers:
- database schema stubs for Postgres entities.
- vector collections plan for Qdrant.
- event/log schema definitions for MongoDB.
- runtime contracts including `ObservedPage`, `FormField`, `ApplicationAction`, `ApplicationRun`, `FailureReport`, `CaptchaChallenge`, and `PortalSession`.
- API contracts for profile CRUD, job search, job queue, application run control, and log streaming.
- local config contract for `config/portal_accounts.local.toml`, `config/profile.local.toml`, and related ignored files.
- application state machine states and transition rules.
- error code taxonomy shared across backend, runtime, and frontend.
- Acceptance criteria:
- backend and runtime can implement independently from the same contract docs.
- all core entities and events have stable names, ids, and lifecycle expectations.
- config file shapes are documented well enough to support local-only secrets without external auth tooling.

### Milestone 2: Backend, Persistence, and Discovery

- Primary owners: backend/data agent.
- Depends on: Milestone 1.
- Delivers:
- FastAPI service with basic endpoints and routing into discovery, profile, resume, answer-bank, and run-control services.
- SQLAlchemy models and migrations for canonical data.
- repositories and service layer for jobs, applications, sessions, answers, and artifacts.
- job discovery connectors for Greenhouse, Ashby, Lever-style pages, and a generic scraper fallback.
- deduplication and ranking pipeline with semantic scoring.
- OpenAI-backed embedding generation and Qdrant storage.
- Acceptance criteria:
- a discovery run can ingest jobs into Postgres with embeddings and dedupe metadata.
- jobs can be queried by filters and ranked relevance.
- backend endpoints are stable enough for frontend and runtime integration.

### Milestone 3: Browser Automation Runtime

- Primary owners: browser automation builder agent.
- Depends on: Milestone 1 and Milestone 2.
- Delivers:
- Python application run coordinator and resumable state machine.
- Playwright-based observer, planner, executor, and validator layers.
- deterministic field mapping plus OpenAI structured reasoning for ambiguous steps.
- CAPTCHA detection and OpenAI vision integration.
- login flow handling, session reuse, and local credential loading from config files.
- pause/resume checkpoints and manual takeover hooks.
- site-specific override mechanism keyed by domain and template fingerprint.
- Acceptance criteria:
- the runtime can open an apply URL, observe the page, choose a valid next action, execute it, and persist the result.
- runs survive process restarts by resuming from persisted state.
- low-confidence conditions pause cleanly with enough evidence for manual continuation.

### Milestone 4: Local Frontend and Operator UX

- Primary owners: frontend agent.
- Depends on: Milestone 2 and Milestone 3 contracts/endpoints being stable.
- Delivers:
- React dashboard for resumes, profile data, answer bank, job preferences, discovered jobs, active applications, failures, and completed submissions.
- live execution log viewer and screenshot timeline.
- edit-and-resume UX for missing answers, auth interruptions, and CAPTCHA/manual tasks.
- per-job resume selection and run controls.
- Acceptance criteria:
- a local user can configure the system end-to-end without touching the database.
- the UI reflects live application state and can resume paused runs.
- frontend only depends on published API/contracts, not private backend internals.

### Milestone 5: Observability, Recovery, and QA Hardening

- Primary owners: infra/QA agent, planner/reviewer agent.
- Depends on: Milestone 2, Milestone 3, and Milestone 4.
- Delivers:
- structured event logging, browser artifacts, decision logs, and replay tooling.
- integration and recovery tests across discovery, runtime, and resume flows.
- rate limiting, pacing, cooldowns, and anti-fragility safeguards.
- backup/restore scripts for local data stores and artifacts.
- rules docs in `[.cursor/rules](.cursor/rules)` and skills/hooks plan.
- Acceptance criteria:
- common failure modes can be reproduced, diagnosed, and resumed.
- the system provides enough logs and artifacts to debug a failed application without rerunning blindly.
- pacing and cooldown policies prevent repeated brittle failures against the same portal.

### Milestone 6: Outreach and Learning Extensions

- Primary owners: backend/data agent, frontend agent, planner/reviewer agent.
- Depends on: Milestone 5.
- Delivers:
- outreach data model and queue.
- recruiter/contact enrichment integration points for LinkedIn, RocketReach, or similar providers.
- personalized draft generation using job context plus stored templates.
- adaptive learning from accepted answers, successful mappings, and recurrent failures.
- Acceptance criteria:
- outreach remains a review-first workflow.
- learned mappings improve future runs without bypassing contract validation.
- extension work does not destabilize the core application pipeline.

## System Design

### 1. Job Discovery Engine

- Start API-first with Greenhouse and Ashby public endpoints, then add Lever-style pages and a generic company careers scraper.
- Use `httpx` + `BeautifulSoup` or `selectolax` for static HTML parsing.
- Use Playwright only when a site requires client-side rendering for discovery.
- Normalize all results into a single `JobPosting` contract with source metadata, posting date, canonical URL, and raw payload references.
- Deduplicate using a composite fingerprint of normalized company, normalized title, canonicalized URL, and semantic similarity over the description embedding.
- Rank with a hybrid model: exact-title score, semantic similarity to preferred roles, location match, remote match, experience fit, recency decay, and blacklist penalties.

### 2. Dynamic Form Interpretation

- Generalize parsing across sites through a normalized page model rather than site-specific CSS selectors.
- Build a deterministic intermediate model from the DOM:
- `ObservedPage` with URL, title, step indicator, active dialogs, visible sections, submit candidates, and validation state.
- `FormField` with label, control type, required status, visible state, current value, options, help text, nearby text, and DOM path hints.
- `ActionTarget` with type, locator metadata, safety constraints, and expected postcondition.
- Use deterministic logic first for common field mapping, validation parsing, page transition checks, and upload handling.
- Use OpenAI only when meaning is ambiguous, a branching decision is unclear, a long-form answer is needed, or vision is required.

### 3. Application Runtime

- The core loop is `observe -> reason -> act -> verify -> checkpoint`.
- One persisted `ApplicationRun` is created per attempted job application.
- Each action generates an event, optional artifact, updated state snapshot, and retry metadata.
- Multi-page forms are handled by repeated observation and transition verification, not by hardcoded macro scripts.
- Conditional flows are handled by re-observing after every state-changing action and diffing fields/sections.

### 4. Authentication and Local Secrets

- Store website credentials in local ignored files such as `config/portal_accounts.local.toml`.
- Allow a default `username`, `email`, and `password` plus per-domain overrides.
- Persist browser cookies and session state under a local session directory, one subdirectory per portal/domain.
- Support MFA pause points for email/SMS/device approval and optionally TOTP in local config later.
- No in-app user auth layer is required for the first local-only version.

### 5. CAPTCHA Handling

- Detect CAPTCHA by known DOM signatures, iframe sources, challenge text, or blocked progression patterns.
- Capture a screenshot and cropped challenge region when triggered.
- Send the crop plus local context to an OpenAI vision-capable model with a narrow response schema.
- Permit automated handling only for supported low-risk challenges with high confidence.
- Otherwise create a `manual_task` and pause the run at the exact checkpoint.

### 6. Frontend

- Keep the UI intentionally thin.
- Use React + TypeScript with Vite for a fast local dashboard.
- Required screens:
- profile data and eligibility.
- resume library and version selection.
- answer bank and reusable long-form responses.
- job discovery results and ranking inspection.
- applications queue with `queued`, `running`, `paused`, `submitted`, and `failed`.
- application detail with live logs, screenshots, decisions, and manual resume actions.

### 7. Storage

- **Postgres** for canonical entities and run snapshots:
- `profiles`, `job_preferences`, `resumes`, `resume_versions`, `cover_letters`, `answer_bank`, `jobs`, `job_rankings`, `applications`, `application_runs`, `application_steps`, `portal_accounts_meta`, `manual_tasks`, `domain_policies`.
- **Qdrant** for semantic retrieval:
- `job_embeddings`, `resume_chunks`, `answer_embeddings`, `failure_patterns`.
- **MongoDB** for append-only events:
- `application_events`, `llm_decisions`, `browser_events`, `operator_actions`.
- **Local artifacts / MinIO** for files:
- resumes, screenshots, Playwright traces, DOM snapshots, raw job payloads, and CAPTCHA crops.

## Data Flow

1. The user enters profile data, resume variants, answers, job preferences, and local portal config values.
2. FastAPI validates inputs and stores canonical state in Postgres, embeddings in Qdrant, events in MongoDB, and files in local artifact storage.
3. A discovery run fetches jobs from ATS APIs and scrapers, normalizes them, deduplicates them, ranks them, and stores the results.
4. The user reviews or auto-queues selected jobs.
5. The API creates an `ApplicationRun` and routes it to the Python runtime coordinator.
6. The runtime loads the right profile snapshot, resume selection, prior answers, and portal session data.
7. The browser worker opens the application page and produces an `ObservedPage`.
8. Deterministic logic fills obvious fields and identifies unresolved requirements.
9. OpenAI structured reasoning resolves ambiguous fields, step navigation, long-form answers, and vision cases.
10. The executor performs exactly one validated action at a time and stores artifacts plus result events.
11. If the run reaches a pause condition, the frontend surfaces the blocker and lets the user correct data or take over.
12. When resumed, the runtime continues from the saved checkpoint instead of replaying the entire application.
13. On success, the system records confirmation data and final artifacts.

## Agent Loop Pseudocode

```python
async def run_application(run_id: str) -> RunResult:
    run = await runs_repo.load(run_id)
    page = await browser.open_or_restore(run)

    while not run.is_terminal():
        observed = await observer.capture(page)
        await event_log.append("page_observed", run_id, observed.minimized())

        if captcha_detector.is_present(observed):
            challenge = await captcha_service.inspect(observed)
            if challenge.requires_manual:
                return await runtime.pause(run_id, reason="captcha", payload=challenge)
            await executor.apply_captcha_solution(page, challenge.solution)
            await checkpoints.save(run_id, page_state=await observer.snapshot(page))
            continue

        deterministic = planner.map_known_fields(
            observed=observed,
            profile=run.profile_snapshot,
            answers=run.answer_context,
        )
        unresolved = planner.find_gaps(observed, deterministic)

        plan = deterministic
        if unresolved or planner.requires_reasoning(observed):
            context = await retrieval.build_context(run, observed, unresolved)
            llm_plan = await openai_client.reason_next_action(
                observed=observed.reduced(),
                deterministic_plan=deterministic,
                context=context,
            )
            await event_log.append("llm_decision", run_id, llm_plan)

            if llm_plan.requires_human or llm_plan.confidence < 0.65:
                return await runtime.pause(
                    run_id,
                    reason="low_confidence",
                    payload={"observed": observed, "decision": llm_plan},
                )

            plan = planner.merge(deterministic, llm_plan)

        result = await executor.perform_next_action(page, plan)
        await event_log.append("action_result", run_id, result)
        await checkpoints.save(run_id, page_state=await observer.snapshot(page))

        if result.submitted:
            verification = await verifier.confirm_submission(page)
            return await runtime.complete(run_id, verification)

        if result.blocked or result.validation_errors:
            recovery = await recovery_engine.try_fix(page, observed, result)
            if not recovery.ok:
                return await runtime.pause(run_id, reason="recovery_failed", payload=recovery)

        run = await runs_repo.refresh(run_id)

    return RunResult(status=run.status)
```

## Failure Modes and Mitigations

- **Portal layout drift**: keep DOM extraction generic, then layer domain overrides keyed by hostname and template fingerprint.
- **Hidden conditional fields**: re-observe after every action and diff the visible field set before proceeding.
- **Ambiguous field meaning**: use OpenAI structured reasoning only for unresolved fields and pause if confidence is low.
- **Submission blocked with no visible error**: inspect validation messages, disabled-state causes, unchecked acknowledgements, and hidden required fields before escalating.
- **LLM hallucinated actions**: require strict schema output and validate every target against the current DOM before execution.
- **Infinite loops**: cap repeated page fingerprints, repeated actions, and repeated low-information retries.
- **Auth/session expiry**: detect redirects to login pages, refresh the session, and resume from the latest checkpoint.
- **CAPTCHA failure**: classify supported vs unsupported challenges and default to manual continuation rather than blind retries.
- **Bot suspicion or rate limits**: use per-domain pacing, cooldowns, and concurrency caps.
- **Process crash**: persist run state, checkpoints, events, and artifacts after each action so the runtime can resume.
- **Bad answer or upload data**: validate resume file types, answer availability, and profile completeness before launching the run.

## Key Design Decisions

### How Dynamic HTML Parsing Is Generalized

- Use a normalized form/page model that abstracts away site-specific markup.
- Derive labels from `label`, `aria-*`, legends, placeholders, and nearby visible text.
- Build domain-specific overrides only after repeated failures on a fingerprinted template.

### Where LLM Reasoning Is Used

- Deterministic logic handles DOM extraction, field typing, standard mappings, validation parsing, retries, rate limiting, and state transitions.
- OpenAI handles ambiguous field semantics, multi-step branching when signals conflict, long-form answer drafting, and vision-based challenge interpretation.

### How Brittle Failures Are Prevented

- Persist state after every meaningful action.
- Take one validated action at a time.
- Keep artifact trails for replay and diagnosis.
- Escalate uncertain cases to the user rather than forcing speculative automation.

### DOM vs Vision Tradeoff

- Default to DOM-first because it is cheaper, faster, and easier to validate.
- Use vision when DOM semantics are incomplete, misleading, or challenge-driven.
- Never make screenshot-only control the primary automation path.

### Cost Controls

- Prefer ATS APIs and lightweight HTTP scraping before browser automation.
- Reduce model context to structured page summaries and retrieved evidence.
- Reuse successful field mappings and prior accepted answers.
- Store full traces only for failures, retries, or selected samples.

### Scalability

- Keep API, discovery, and runtime services logically separate so they can be split later if needed.
- Use per-domain queues and concurrency rules.
- Preserve a local-first architecture while keeping interfaces clean enough for future service extraction.

### Security

- Local-only secrets files remain outside version control.
- Redact sensitive values from operator-visible logs by default.
- Separate artifact retention from canonical entity storage.
- Keep credential/config read paths narrow and auditable.

## Tech Stack

- **Backend API**: FastAPI, Pydantic v2, Uvicorn.
- **ORM and migrations**: SQLAlchemy 2.x, Alembic.
- **Browser automation**: Playwright Python.
- **Async/background execution**: Python worker processes coordinated by the backend runtime layer; queue implementation can stay simple and local-first.
- **LLM + vision**: OpenAI Python SDK using structured outputs and a shared client wrapper.
- **Embeddings**: OpenAI embeddings stored in Qdrant.
- **SQL**: PostgreSQL 16.
- **Vector DB**: Qdrant.
- **Event store**: MongoDB.
- **Artifact storage**: local filesystem first, with MinIO as the compatible local object-store option if needed.
- **Frontend**: React, TypeScript, Vite, TanStack Query, React Hook Form.
- **Testing**: pytest, Playwright tests, contract tests, integration tests.
- **Infra**: Docker Compose for local orchestration.

## Core vs Extension Roadmap

### Core Build

- local-only single-user workflow.
- Python backend, discovery pipeline, and browser runtime.
- React operator UI.
- OpenAI-backed reasoning and vision.
- local config-based portal credentials.
- pause/resume and manual takeover.
- observability and failure recovery.

### Extension Build

- outreach queue and recruiter enrichment integrations.
- adaptive learning from prior runs.
- broader ATS and portal override coverage.
- stronger rules/skills automation for future agent contributors.

## Build vs Buy Decisions

- **Build** the normalized form model, application state machine, browser executor, answer retrieval layer, and override system.
- **Buy** OpenAI API access rather than self-hosting models.
- **Build first, buy later** for discovery connectors; start with direct ATS endpoints and only add third-party aggregators if maintenance becomes the bottleneck.
- **Buy optionally** recruiter enrichment providers in the extension phase.
- **Do not buy** an external app auth system for the first local-only version.
- **Do not buy** a generic agent framework unless it proves it can preserve the same strict contracts and resumability as the custom runtime.
