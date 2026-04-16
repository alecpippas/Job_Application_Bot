#!/usr/bin/env python3
"""
Minimal HTTP smoke for Milestone 4 (operator UI guardrails; not a substitute for M5 e2e).

Requires the API already running (same as infra/smoke_m2.py), e.g.:
  uvicorn backend.api.main:app --host 127.0.0.1 --port 8000

Checks:
  1) GET /health — 200, JSON status ok
  2) GET /api/profile — 200 with success envelope, or 404 with PROFILE_NOT_FOUND (empty DB)

Exit: 0 on success, 1 on failure.

Environment:
  JOB_BOT_PUBLIC_BASE_URL — API base (default http://127.0.0.1:8000)
"""
from __future__ import annotations

import os
import sys

import httpx

DEFAULT_BASE = os.environ.get("JOB_BOT_PUBLIC_BASE_URL", "http://127.0.0.1:8000").rstrip("/")


def check_health(client: httpx.Client, base: str) -> None:
    r = client.get(f"{base}/health", timeout=10.0)
    r.raise_for_status()
    body = r.json()
    if body.get("status") != "ok":
        raise RuntimeError(f"Unexpected /health body: {body}")


def check_profile_envelope(client: httpx.Client, base: str) -> None:
    r = client.get(f"{base}/api/profile", timeout=10.0)
    if r.status_code == 404:
        body = r.json()
        err = body.get("error") or {}
        if err.get("code") != "PROFILE_NOT_FOUND":
            raise RuntimeError(f"Unexpected /api/profile 404: {body}")
        return
    r.raise_for_status()
    body = r.json()
    if body.get("error") is not None:
        raise RuntimeError(f"Unexpected error in success response: {body}")
    if body.get("data") is None:
        raise RuntimeError(f"Missing data in /api/profile response: {body}")


def main() -> int:
    base = DEFAULT_BASE
    try:
        with httpx.Client() as client:
            check_health(client, base)
            check_profile_envelope(client, base)
    except Exception as e:
        print(f"M4 API smoke failed ({base}): {e}", file=sys.stderr)
        return 1
    print(f"M4 API smoke OK ({base})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
