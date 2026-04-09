"""Legal ApplicationRun status transitions (APPLICATION_STATE_MACHINE.md)."""

from __future__ import annotations

from typing import Literal

RunStatus = Literal["queued", "running", "paused", "submitted", "failed", "cancelled"]

_TRANSITIONS: dict[tuple[str, str], bool] = {
    ("queued", "running"): True,
    ("queued", "cancelled"): True,
    ("running", "paused"): True,
    ("running", "submitted"): True,
    ("running", "failed"): True,
    ("running", "cancelled"): True,
    ("paused", "running"): True,
    ("paused", "failed"): True,
    ("paused", "cancelled"): True,
}


def is_transition_allowed(from_status: str, to_status: str) -> bool:
    if from_status == to_status:
        return True
    if from_status in ("submitted", "failed", "cancelled"):
        return False
    return _TRANSITIONS.get((from_status, to_status), False)


def assert_transition(from_status: str, to_status: str) -> None:
    if not is_transition_allowed(from_status, to_status):
        raise ValueError(f"Illegal transition {from_status!r} -> {to_status!r}")
