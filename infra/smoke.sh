#!/usr/bin/env bash
# M2 smoke: requires API (uvicorn) and Postgres. Run from repo root.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
exec python infra/smoke_m2.py "$@"
