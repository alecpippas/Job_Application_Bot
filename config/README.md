# Local Config Strategy

This project is local-first and single-user.

## Secrets and Sensitive Data

- Store site credentials in local files only.
- Keep local config files out of version control.
- Recommended files:
  - `config/portal_accounts.local.toml`
  - `config/profile.local.toml`
  - `config/runtime.local.toml`

## Checked-In Templates

- Commit only template files ending in `.example.toml`.
- Do not commit real usernames, passwords, API keys, or session cookies.

## Minimum Permissions

- Restrict read access on local config files to your user account.
- Rotate credentials if local files are ever exposed.
