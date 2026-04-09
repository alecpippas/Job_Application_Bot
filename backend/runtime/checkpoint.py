"""Checkpoint blob for pause/resume and process restart (RUNTIME_CONTRACTS checkpoint invariants)."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class RunCheckpoint:
    """Persisted checkpoint JSON (stored as artifact bytes)."""

    run_id: str
    step_index: int
    apply_url: str
    page_fingerprint: str | None
    phase: str  # navigate | fill | verify
    filled_field_ids: list[str] = field(default_factory=list)
    submitted_clicked: bool = False
    verified_submission: bool = False
    recovery_attempts: int = 0
    extra: dict[str, Any] = field(default_factory=dict)

    def to_json_bytes(self) -> bytes:
        return json.dumps(asdict(self), sort_keys=True).encode("utf-8")

    @classmethod
    def from_json_bytes(cls, raw: bytes) -> "RunCheckpoint":
        data = json.loads(raw.decode("utf-8"))
        extra = data.get("extra") or {}
        return cls(
            run_id=data["run_id"],
            step_index=int(data["step_index"]),
            apply_url=data["apply_url"],
            page_fingerprint=data.get("page_fingerprint"),
            phase=data["phase"],
            filled_field_ids=list(data.get("filled_field_ids") or []),
            submitted_clicked=bool(data.get("submitted_clicked", False)),
            verified_submission=bool(data.get("verified_submission", False)),
            recovery_attempts=int(data.get("recovery_attempts", 0)),
            extra=dict(extra),
        )
