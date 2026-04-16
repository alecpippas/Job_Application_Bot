#!/usr/bin/env python3
"""
Archive the local artifact directory (default: data/artifacts) to a tar.gz file.

Uses JOB_BOT_ARTIFACT_DIR when set (same env as backend.core.settings.Settings.artifact_dir).

Example:
  python infra/backup_artifacts.py -o backups/artifacts-20260416.tar.gz

Pure Python (tarfile); does not require Postgres client tools.
"""
from __future__ import annotations

import argparse
import os
import tarfile
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description="Tar.gz backup of JOB_BOT_ARTIFACT_DIR")
    parser.add_argument(
        "-o",
        "--output",
        required=True,
        help="Output .tar.gz path",
    )
    args = parser.parse_args()

    from backend.core.settings import get_settings

    root = Path(os.environ.get("JOB_BOT_ARTIFACT_DIR", str(get_settings().artifact_dir))).resolve()
    if not root.exists():
        print(f"Artifact dir does not exist (nothing to archive): {root}")
        return 0

    out = Path(args.output).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)

    with tarfile.open(out, "w:gz") as tf:
        tf.add(root, arcname=root.name)

    print(f"Wrote archive: {out} (from {root})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
