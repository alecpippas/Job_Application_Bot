#!/usr/bin/env python3
"""
Milestone 5 smoke: print resolved artifact directory (no network, no Postgres).

Requires: pip install -e . (same as other infra smoke scripts).

Use to verify JOB_BOT_ARTIFACT_DIR / defaults before backup or debugging.
"""
from __future__ import annotations

import sys


def main() -> int:
    try:
        from backend.core.settings import get_settings
    except ImportError as e:
        print("Install the package first: pip install -e .", e, file=sys.stderr)
        return 1

    s = get_settings()
    root = s.artifact_dir.resolve()
    print(f"artifact_dir={root}")
    print(f"database_url_host={s.database_url.split('@')[-1] if '@' in s.database_url else s.database_url}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
