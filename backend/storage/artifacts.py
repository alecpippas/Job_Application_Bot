from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy.orm import Session

from backend.core.ids import new_id
from backend.core.settings import get_settings
from backend.db.models import Artifact


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def ensure_artifact_dirs() -> None:
    settings = get_settings()
    settings.artifact_dir.mkdir(parents=True, exist_ok=True)
    (settings.artifact_dir / "uploads").mkdir(parents=True, exist_ok=True)
    (settings.artifact_dir / "raw_jobs").mkdir(parents=True, exist_ok=True)


def save_uploaded_file(
    db: Session,
    *,
    file_bytes: bytes,
    original_name: str,
    content_type: str,
) -> Artifact:
    """Persist bytes to storage and create Artifact row."""
    ensure_artifact_dirs()
    settings = get_settings()
    aid = new_id("artifact")
    ext = Path(original_name).suffix[:16] or ".bin"
    dest_name = f"{aid}{ext}"
    dest = settings.artifact_dir / "uploads" / dest_name
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        dest.write_bytes(file_bytes)
    except OSError:
        raise
    art = Artifact(
        id=aid,
        content_type=content_type or "application/octet-stream",
        size_bytes=len(file_bytes),
        storage_key=f"uploads/{dest_name}",
        created_at=_utcnow(),
    )
    db.add(art)
    db.flush()
    return art


def artifact_absolute_path(artifact: Artifact) -> Path:
    settings = get_settings()
    return settings.artifact_dir / artifact.storage_key


def delete_artifact_file(artifact: Artifact) -> None:
    p = artifact_absolute_path(artifact)
    if p.is_file():
        p.unlink()
