# Local Config Formats

## Purpose

Define the local-only configuration files used for credentials, applicant profile data, and runtime settings in the single-user desktop deployment model.

## Status

- Current status: `Draft`
- Primary drafting owner: backend/data agent
- Review partners: browser automation builder agent and infra/QA agent
- Reconciliation owner: planner/reviewer agent

## Scope

This document covers:

- supported local config files
- required top-level sections
- naming rules for keys
- secret-handling boundaries

This document does not yet define:

- every field for every file
- config validation implementation details
- migration strategy between versions

## Related Documents

- [Contract Conventions](../CONVENTIONS.md)
- [API Contracts](../api/API_CONTRACTS.md)
- [Runtime Contracts](../runtime/RUNTIME_CONTRACTS.md)
- [Error Codes](../errors/ERROR_CODES.md)

## Conventions Used

- config files use TOML
- keys use `snake_case`
- local-only files use the `.local.toml` suffix
- checked-in templates use the `.example.toml` suffix

## File Rules

- local config files are ignored by git
- `.example.toml` files are checked in
- no secrets are stored in docs or committed files
- runtime code should fail clearly when required local files are missing

## Required Config Files

### `config/portal_accounts.local.toml`

The draft should define:

- default credential keys
- per-portal override structure
- optional MFA-related fields
- safe handling rules for session-related references

### `config/profile.local.toml`

The draft should define:

- identity section
- contact section
- eligibility section
- preference-related values that are local rather than user-editable through the UI

### `config/runtime.local.toml`

The draft should define:

- OpenAI client settings
- concurrency and pacing settings
- artifact path overrides
- retry and checkpoint toggles

## Required Config Definition Template

Each config file section should eventually define:

1. section name
2. required keys
3. optional keys
4. defaulting behavior
5. sensitivity level
6. validation rules

## Open Questions

- Which profile fields belong in local config versus the database-backed profile UI?
- Should TOTP seeds be supported in local config from the start or deferred?
- Which runtime settings are safe to expose in the UI versus remaining file-only?

## Change Log

- Milestone 1 structure seeded by planner/reviewer agent.
