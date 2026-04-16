"""Per-domain outbound pacing (M5, ERROR_CODES.RATE_LIMIT_DOMAIN_THROTTLED, DB_SCHEMA_STUBS.domain_policies)."""

from __future__ import annotations

from datetime import datetime, timezone
from urllib.parse import urlparse

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.core.settings import get_settings
from backend.db.models import DomainPacingState, DomainPolicy


class DomainPacingBlocked(Exception):
    """Raised when min_delay policy blocks the next fetch for a host."""


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def normalize_domain(host: str | None) -> str | None:
    if not host or not str(host).strip():
        return None
    h = str(host).strip().lower()
    if h.startswith("www."):
        h = h[4:]
    return h


def domain_for_board(vendor: str, params: dict) -> str | None:
    """Best-effort hostname for outbound HTTP to a resolved board."""
    url = str(params.get("careers_url") or params.get("company_page_url") or "").strip()
    if url:
        parsed = urlparse(url if "://" in url else f"https://{url}")
        return normalize_domain(parsed.hostname)
    v = vendor.lower()
    if v == "greenhouse":
        return "boards-api.greenhouse.io"
    if v == "ashby":
        return "jobs.ashbyhq.com"
    return None


def acquire_domain_fetch_slot(db: Session, domain: str) -> None:
    """
    Enforce min_delay_ms between outbound requests to the same host.

    Uses domain_policies when present; otherwise default_domain_min_delay_ms from settings.
    Updates domain_pacing_state.last_request_at when the slot is acquired.
    """
    settings = get_settings()
    if not settings.domain_pacing_enabled:
        return
    key = normalize_domain(domain)
    if not key:
        return

    pol = db.execute(select(DomainPolicy).where(DomainPolicy.domain == key)).scalars().first()
    if pol is not None and not pol.is_enabled:
        return
    min_delay_ms = settings.default_domain_min_delay_ms
    if pol is not None:
        min_delay_ms = max(min_delay_ms, pol.min_delay_ms)

    if min_delay_ms <= 0:
        row = db.execute(
            select(DomainPacingState).where(DomainPacingState.domain == key).with_for_update()
        ).scalars().first()
        now = _utcnow()
        if row:
            row.last_request_at = now
        else:
            db.add(DomainPacingState(domain=key, last_request_at=now))
        db.flush()
        return

    row = db.execute(
        select(DomainPacingState).where(DomainPacingState.domain == key).with_for_update()
    ).scalars().first()
    now = _utcnow()
    if row is not None:
        elapsed_ms = (now - row.last_request_at).total_seconds() * 1000.0
        if elapsed_ms < float(min_delay_ms):
            raise DomainPacingBlocked(key)
        row.last_request_at = now
    else:
        db.add(DomainPacingState(domain=key, last_request_at=now))
    db.flush()
