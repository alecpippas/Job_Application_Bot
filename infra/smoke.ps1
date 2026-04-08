# M2 smoke: requires API (uvicorn) and Postgres. Run from repo root.
# Optional: $env:JOB_BOT_DATABASE_URL, $env:JOB_BOT_PUBLIC_BASE_URL

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

python infra/smoke_m2.py @args
exit $LASTEXITCODE
