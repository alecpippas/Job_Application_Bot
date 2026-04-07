from __future__ import annotations

import uuid


def new_id(prefix: str) -> str:
    """Return a stable prefixed string id (hex suffix for local uniqueness)."""
    return f"{prefix}_{uuid.uuid4().hex}"


def ensure_prefix(id_str: str, prefix: str) -> bool:
    return id_str.startswith(prefix + "_")
