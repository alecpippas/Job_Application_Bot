"""Persist binary artifacts (screenshots, DOM, checkpoints) — mirrors storage pattern without owning backend/storage."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy.orm import Session

from backend.core.ids import new_id
from backend.core.settings import get_settings
from backend.db.models import Artifact


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def save_bytes(
    db: Session,
    *,
    file_bytes: bytes,
    content_type: str,
    relative_dir: str,
    filename_suffix: str,
) -> Artifact:
    """Write under artifact_dir/relative_dir and insert Artifact row."""
    settings = get_settings()
    base = settings.artifact_dir / relative_dir
    base.mkdir(parents=True, exist_ok=True)
    aid = new_id("artifact")
    dest_name = f"{aid}{filename_suffix}"
    dest = base / dest_name
    dest.write_bytes(file_bytes)
    art = Artifact(
        id=aid,
        content_type=content_type,
        size_bytes=len(file_bytes),
        storage_key=f"{relative_dir}/{dest_name}",
        created_at=_utcnow(),
    )
    db.add(art)
    db.flush()
    return art
