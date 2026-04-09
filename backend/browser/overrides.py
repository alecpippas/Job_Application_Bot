"""Site overrides keyed by hostname and page fingerprint (Milestone 3 extension mechanism)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class SiteOverride:
    """Optional hints merged into planning/execution."""

    extra_wait_ms: int = 0
    submit_selector: str | None = None
    skip_field_ids: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


# Registry: (hostname, fingerprint_prefix or "*") -> SiteOverride
_REGISTRY: dict[tuple[str, str], SiteOverride] = {}


def register_override(hostname: str, fingerprint_prefix: str, override: SiteOverride) -> None:
    _REGISTRY[(hostname.lower(), fingerprint_prefix)] = override


def resolve_override(hostname: str, page_fingerprint: str) -> SiteOverride | None:
    h = hostname.lower()
    best: SiteOverride | None = None
    best_len = -1
    for (hn, fp), ov in _REGISTRY.items():
        if hn != h:
            continue
        if fp == "*":
            if best is None:
                best = ov
            continue
        if page_fingerprint.startswith(fp) and len(fp) > best_len:
            best = ov
            best_len = len(fp)
    return best


def clear_registry() -> None:
    _REGISTRY.clear()
