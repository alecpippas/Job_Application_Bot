#!/usr/bin/env python3
"""
Restore a pg_dump custom-format backup into the Job Bot Postgres database.

Uses JOB_BOT_DATABASE_URL (same as backend). Typical use: restore into an empty
database (create the database first if needed). Review pg_restore semantics
before running against production data.

Example (repository root, with pip install -e .):
  python infra/restore_postgres.py -i backups/jobbot.dump

Requires: pg_restore on PATH.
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
        raise SystemExit("Database URL must include a username for pg_restore")
    return {
        "host": u.host or "localhost",
        "port": int(u.port or 5432),
        "user": u.username,
        "password": u.password or "",
        "dbname": unquote(dbname) if dbname else "",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="pg_restore for Job Bot Postgres")
    parser.add_argument(
        "-i",
        "--input",
        required=True,
        help="Input .dump file (pg_dump -Fc format)",
    )
    parser.add_argument(
        "--database-url",
        help="Override JOB_BOT_DATABASE_URL",
    )
    parser.add_argument(
        "--clean",
        action="store_true",
        help="Pass --clean to pg_restore (drops objects before recreate; use with care)",
    )
    args = parser.parse_args()
    if shutil.which("pg_restore") is None:
        raise SystemExit(
            "pg_restore not found on PATH. Install PostgreSQL client tools "
            "(e.g. postgresql-client on Linux, or the Postgres distribution on Windows)."
        )

    url = args.database_url or _sqlalchemy_url_from_env()
    c = _pg_conn_args(url)
    env = os.environ.copy()
    if c["password"]:
        env["PGPASSWORD"] = str(c["password"])

    cmd = [
        "pg_restore",
        "-h",
        str(c["host"]),
        "-p",
        str(c["port"]),
        "-U",
        str(c["user"]),
        "-d",
        str(c["dbname"]),
        "--no-owner",
        "-v",
    ]
    if args.clean:
        cmd.append("--clean")
    cmd.append(args.input)

    subprocess.run(cmd, check=True, env=env)
    print(f"Restored from: {args.input}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
