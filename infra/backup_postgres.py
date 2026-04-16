#!/usr/bin/env python3
"""
Logical backup of the Job Bot Postgres database using pg_dump (custom format).

Uses JOB_BOT_DATABASE_URL (same as backend; default matches infra/README.md).

Example (repository root, with pip install -e .):
  python infra/backup_postgres.py -o backups/jobbot.dump

Requires: pg_dump on PATH.
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
from urllib.parse import unquote

from sqlalchemy.engine import make_url


def _sqlalchemy_url_from_env() -> str:
    return os.environ.get(
        "JOB_BOT_DATABASE_URL",
        "postgresql+psycopg://postgres:postgres@localhost:5432/jobbot",
    )


def _pg_conn_args(sqlalchemy_url: str) -> dict[str, str | int | None]:
    u = make_url(sqlalchemy_url)
    if not u.drivername.startswith("postgresql"):
        raise SystemExit(f"Unsupported database URL driver: {u.drivername}")
    dbname = u.database or ""
    if u.username is None:
        raise SystemExit("Database URL must include a username for pg_dump")
    return {
        "host": u.host or "localhost",
        "port": int(u.port or 5432),
        "user": u.username,
        "password": u.password or "",
        "dbname": unquote(dbname) if dbname else "",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="pg_dump backup for Job Bot Postgres")
    parser.add_argument(
        "-o",
        "--output",
        required=True,
        help="Output file path (.dump custom format)",
    )
    parser.add_argument(
        "--database-url",
        help="Override JOB_BOT_DATABASE_URL",
    )
    args = parser.parse_args()
    if shutil.which("pg_dump") is None:
        raise SystemExit(
            "pg_dump not found on PATH. Install PostgreSQL client tools "
            "(e.g. postgresql-client on Linux, or the Postgres distribution on Windows)."
        )

    url = args.database_url or _sqlalchemy_url_from_env()
    c = _pg_conn_args(url)
    env = os.environ.copy()
    if c["password"]:
        env["PGPASSWORD"] = str(c["password"])

    cmd = [
        "pg_dump",
        "-h",
        str(c["host"]),
        "-p",
        str(c["port"]),
        "-U",
        str(c["user"]),
        "-F",
        "c",
        "-f",
        args.output,
        str(c["dbname"]),
    ]
    subprocess.run(cmd, check=True, env=env)
    print(f"Wrote backup: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
