#!/usr/bin/env python3
"""
Smoke checks against a running API + Postgres (Milestone 2 baseline + M2.1 intent discovery).

Normative product model: docs/architecture/DISCOVERY_INTENT_AND_RESOLUTION.md
Milestone: docs/milestones/MILESTONE_2_1.md

Prerequisites:
  - docker compose -f infra/docker-compose.yml up -d
  - pip install -e .
  - alembic -c backend/db/alembic.ini upgrade head
  - uvicorn backend.api.main:app --host 127.0.0.1 --port 8000

Checks:
  1) GET /health
  2) Postgres reachable (JOB_BOT_DATABASE_URL)
  3) POST /api/discovery-runs + poll GET /api/discovery-runs/{id} until terminal

Discovery modes (--discovery-kind):
  - legacy (default): body uses env-scoped connectors (sources/max_jobs); see .env.example.
  - intent: intent-first POST per API_CONTRACTS + M2.1 (still performs real HTTP resolution
    unless you only validate 202 + polling shape with a run that fails fast).

Exit codes:
  0 — all checks passed
  1 — health/DB failure, or discovery failure in strict mode
  2 — discovery failed with DISCOVERY_SOURCE_UNAVAILABLE only, and
      --allow-missing-discovery-sources was set
"""
from __future__ import annotations

import argparse
import os
import sys
import time

import httpx
from sqlalchemy import create_engine, text

DEFAULT_BASE = os.environ.get("JOB_BOT_PUBLIC_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
DEFAULT_DB = os.environ.get(
    "JOB_BOT_DATABASE_URL",
    "postgresql+psycopg://postgres:postgres@localhost:5432/jobbot",
)
DEFAULT_QDRANT = os.environ.get("JOB_BOT_QDRANT_URL", "http://localhost:6333").rstrip("/")
COOLDOWN = int(os.environ.get("JOB_BOT_DISCOVERY_COOLDOWN_SECONDS", "30"))


def check_health(client: httpx.Client, base: str) -> None:
    r = client.get(f"{base}/health", timeout=10.0)
    r.raise_for_status()
    body = r.json()
    if body.get("status") != "ok":
        raise RuntimeError(f"Unexpected /health body: {body}")


def check_postgres(database_url: str) -> None:
    eng = create_engine(
        database_url,
        pool_pre_ping=True, # Pre-ping the connection to check if it's still alive, this allows the connection to be reused after a period of time.
        connect_args={"connect_timeout": 8}, # Set the connection timeout to 8 seconds which means the connection will be closed if it's not used for 8 seconds.
    )
    with eng.connect() as conn: #eng.connect().__enter__() returns conn, a connection object that is used to execute the query.
        conn.execute(text("SELECT 1"))


def check_qdrant_soft(qdrant_url: str) -> bool:
    try:
        r = httpx.get(f"{qdrant_url}/", timeout=5.0)
        return r.status_code < 500
    except OSError:
        return False


def _legacy_discovery_body() -> dict:
    return {"dry_run": False, "max_jobs": 50}


def _intent_discovery_body(*, dry_run: bool) -> dict:
    """Minimal valid intent (static_seeds_only + explicit domain). May still hit the network."""
    return {
        "dry_run": dry_run,
        "intent": {
            "mode": "full",
            "resolution_strategy": "static_seeds_only",
            "target_companies": [{"name": "Smoke Test Co", "domain": "example.com"}],
            "keywords": [],
            "max_companies": 1,
            "max_jobs_per_board": 10,
        },
    }


def run_discovery_flow(
    client: httpx.Client,
    base: str,
    *,
    timeout_s: float,
    poll_interval_s: float,
    allow_missing_sources: bool,
    discovery_kind: str,
    intent_dry_run: bool,
) -> str:
    if discovery_kind == "intent":
        body = _intent_discovery_body(dry_run=intent_dry_run)
    else:
        body = _legacy_discovery_body()
    for attempt in range(2):
        r = client.post(f"{base}/api/discovery-runs", json=body, timeout=60.0)
        if r.status_code == 429: # status code 429 is "Too Many Requests" which means the request was rate limited.
            if attempt == 0:
                wait = COOLDOWN + 2
                print(f"Discovery cooldown (429); waiting {wait}s and retrying once...", file=sys.stderr)
                time.sleep(wait)
                continue
            r.raise_for_status()
        r.raise_for_status()
        if r.status_code != 202: # status code 202 is "Accepted" which means the request was accepted and will be processed in the background.
            raise RuntimeError(f"Expected 202 from discovery-runs, got {r.status_code}: {r.text[:500]}")
        break
    else:
        raise RuntimeError("Discovery POST failed after retry")

    env = r.json()
    if "data" not in env or env.get("error") is not None:
        raise RuntimeError(f"Invalid envelope: {env}")
    dr_id = env["data"].get("discovery_run_id")
    if not dr_id:
        raise RuntimeError(f"Missing discovery_run_id: {env}")

    deadline = time.monotonic() + timeout_s
    last_status = None
    while time.monotonic() < deadline:
        gr = client.get(f"{base}/api/discovery-runs/{dr_id}", timeout=30.0)
        gr.raise_for_status()
        g = gr.json()
        if g.get("error"):
            raise RuntimeError(f"GET discovery run error envelope: {g}")
        d = g.get("data") or {}
        last_status = d.get("status")
        if last_status in ("completed", "failed"):
            err = d.get("error_code")
            if last_status == "failed" and err == "DISCOVERY_SOURCE_UNAVAILABLE":
                if allow_missing_sources:
                    print(
                        "Discovery failed: DISCOVERY_SOURCE_UNAVAILABLE "
                        "(legacy: no env connectors / intent: no resolvable boards). "
                        "Allowed by --allow-missing-discovery-sources.",
                        file=sys.stderr,
                    )
                    return "skipped_no_sources"
                print(
                    "Discovery failed: DISCOVERY_SOURCE_UNAVAILABLE.\n"
                    "  Legacy path: set connector env vars in .env.example (deprecated primary model).\n"
                    "  Intent path: supply target_companies/keywords and optional JOB_BOT_SERPAPI_API_KEY; "
                    "see docs/architecture/DISCOVERY_INTENT_AND_RESOLUTION.md.",
                    file=sys.stderr,
                )
                sys.exit(1)
            if last_status == "failed":
                print(f"Discovery failed: error_code={err} data={d}", file=sys.stderr)
                sys.exit(1)
            print(f"Discovery completed: id={dr_id} jobs_created={d.get('jobs_created')}")
            return "completed"
        time.sleep(poll_interval_s)

    print(f"Timeout waiting for discovery run {dr_id}; last_status={last_status}", file=sys.stderr)
    sys.exit(1)


def main() -> int:
    p = argparse.ArgumentParser(description="M2 API + DB smoke checks")
    p.add_argument("--base-url", default=DEFAULT_BASE, help="API base URL (no trailing slash)")
    p.add_argument("--database-url", default=DEFAULT_DB, help="SQLAlchemy URL for Postgres ping")
    p.add_argument(
        "--check-qdrant",
        action="store_true",
        help="Warn if Qdrant root does not respond (non-fatal)",
    )
    p.add_argument("--qdrant-url", default=DEFAULT_QDRANT, help="Qdrant HTTP URL")
    p.add_argument(
        "--discovery-kind",
        choices=("legacy", "intent"),
        default="legacy",
        help="POST body shape: legacy env connectors vs M2.1 intent-first (default legacy)",
    )
    p.add_argument(
        "--intent-dry-run",
        action="store_true",
        help="With --discovery-kind intent, set dry_run true (still resolves targets/boards before short-circuit)",
    )
    p.add_argument(
        "--allow-missing-discovery-sources",
        action="store_true",
        help="If discovery fails only with DISCOVERY_SOURCE_UNAVAILABLE, exit 2 instead of 1",
    )
    p.add_argument(
        "--discovery-timeout",
        type=float,
        default=180.0,
        help="Max seconds to poll discovery run (default 180)",
    )
    p.add_argument(
        "--skip-discovery",
        action="store_true",
        help="Only health + Postgres (+ optional Qdrant warn)",
    )
    args = p.parse_args() # parse_args() returns a namespace object that contains the arguments.
    base = args.base_url.rstrip("/")

    try:
        with httpx.Client(headers={"Accept": "application/json"}) as client:
            print("Checking GET /health ...")
            check_health(client, base)
            print("OK")

            print("Checking Postgres ...")
            check_postgres(args.database_url)
            print("OK")

            if args.check_qdrant:
                if check_qdrant_soft(args.qdrant_url):
                    print("Qdrant: OK (root responded)")
                else:
                    print(f"Qdrant: warning — no response from {args.qdrant_url}/", file=sys.stderr)

            if args.skip_discovery:
                print("Skipping discovery (--skip-discovery).")
                return 0

            print("Running discovery POST + poll ...")
            outcome = run_discovery_flow(
                client,
                base,
                timeout_s=args.discovery_timeout,
                poll_interval_s=1.0,
                allow_missing_sources=args.allow_missing_discovery_sources,
                discovery_kind=args.discovery_kind,
                intent_dry_run=args.intent_dry_run,
            )
            if outcome == "skipped_no_sources":
                return 2
            return 0
    except httpx.HTTPError as e:
        print(f"HTTP error: {e}", file=sys.stderr)
        return 1
    except Exception as e:
        print(f"Smoke failed: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
