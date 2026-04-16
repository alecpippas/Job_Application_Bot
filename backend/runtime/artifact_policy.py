"""Artifact and trace policy hooks (M5): size caps, sampling, retention hints (EVENT_SCHEMAS artifact_created).

Paths under `artifact_dir` follow storage layout: `screenshots/{run_id}/`, `dom_snapshots/{run_id}/`,
`traces/{run_id}/`, `checkpoints/{run_id}/` (see RUNTIME_CONTRACTS ObservedPage optional refs).
"""

from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class ArtifactPolicy:
    """Defaults are local-dev friendly; override via JOB_BOT_ARTIFACT_* env (same prefix as Settings)."""

    max_screenshot_bytes: int
    max_dom_snapshot_bytes: int
    max_trace_bytes: int
    screenshot_sample_every_n: int
    trace_sample_rate: float
    dom_snapshot_sample_every_n: int
    retention_hint: str

    @classmethod
    def from_env(cls) -> "ArtifactPolicy":
        return cls(
            max_screenshot_bytes=int(os.environ.get("JOB_BOT_ARTIFACT_MAX_SCREENSHOT_BYTES", str(5 * 1024 * 1024))),
            max_dom_snapshot_bytes=int(os.environ.get("JOB_BOT_ARTIFACT_MAX_DOM_BYTES", str(2 * 1024 * 1024))),
            max_trace_bytes=int(os.environ.get("JOB_BOT_ARTIFACT_MAX_TRACE_BYTES", str(10 * 1024 * 1024))),
            screenshot_sample_every_n=max(1, int(os.environ.get("JOB_BOT_ARTIFACT_SCREENSHOT_SAMPLE_EVERY", "1"))),
            trace_sample_rate=_clamp01(float(os.environ.get("JOB_BOT_ARTIFACT_TRACE_SAMPLE_RATE", "1"))),
            dom_snapshot_sample_every_n=max(1, int(os.environ.get("JOB_BOT_ARTIFACT_DOM_SAMPLE_EVERY", "1"))),
            retention_hint=os.environ.get("JOB_BOT_ARTIFACT_RETENTION_HINT", "standard"),
        )


def _clamp01(x: float) -> float:
    return max(0.0, min(1.0, x))


_default_policy: ArtifactPolicy | None = None


def get_artifact_policy() -> ArtifactPolicy:
    global _default_policy
    if _default_policy is None:
        _default_policy = ArtifactPolicy.from_env()
    return _default_policy


def reset_artifact_policy_for_tests() -> None:
    """Tests may call to re-read env."""
    global _default_policy
    _default_policy = None


def should_sample_trace(*, run_id: str, policy: ArtifactPolicy | None = None) -> bool:
    p = policy or get_artifact_policy()
    if p.trace_sample_rate >= 1.0:
        return True
    if p.trace_sample_rate <= 0.0:
        return False
    h = hashlib.sha256(run_id.encode("utf-8")).hexdigest()
    v = int(h[:8], 16) / 0xFFFFFFFF
    return v < p.trace_sample_rate


def should_capture_screenshot(*, observation_index: int, policy: ArtifactPolicy | None = None) -> bool:
    p = policy or get_artifact_policy()
    if p.screenshot_sample_every_n <= 1:
        return True
    return observation_index % p.screenshot_sample_every_n == 0


def should_capture_dom_snapshot(*, observation_index: int, policy: ArtifactPolicy | None = None) -> bool:
    p = policy or get_artifact_policy()
    if p.dom_snapshot_sample_every_n <= 1:
        return True
    return observation_index % p.dom_snapshot_sample_every_n == 0


def enforce_max_bytes(*, data: bytes, limit: int, kind: str) -> None:
    if len(data) > limit:
        raise ArtifactSizeExceededError(kind=kind, size=len(data), limit=limit)


class ArtifactSizeExceededError(Exception):
    """Maps to ARTIFACT_UPLOAD_FAILED / skip persistence (caller decides)."""

    def __init__(self, *, kind: str, size: int, limit: int) -> None:
        self.kind = kind
        self.size = size
        self.limit = limit
        super().__init__(f"{kind} size {size} exceeds cap {limit}")
