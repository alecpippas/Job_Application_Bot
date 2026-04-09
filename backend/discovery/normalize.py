from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from datetime import datetime
from email.utils import parsedate_to_datetime
from urllib.parse import urlparse, urlunparse


def canonicalize_url(url: str) -> str:
    p = urlparse(url.strip())
    netloc = (p.netloc or "").lower()
    path = p.path or "/"
    if path != "/" and path.endswith("/"):
        path = path.rstrip("/")
    return urlunparse(("https", netloc, path, "", p.query, ""))


def compute_fingerprint(company_name: str, title: str, canonical_url: str) -> str:
    """Stable job identity for upserts; pairs with canonicalize_url for cross-source dedupe (M2.1)."""
    parts = [
        company_name.lower().strip(),
        title.lower().strip(),
        canonicalize_url(canonical_url),
    ]
    raw = "|".join(parts)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


@dataclass
class NormalizedJob:
    source: str
    source_id: str
    # Stable key for JobSource grouping (board token, org slug, careers URL, etc.)
    source_account_key: str
    canonical_url: str
    title: str
    company_name: str
    location_text: str
    is_remote: bool
    employment_type: str
    description_text: str
    posted_at: datetime | None
    fingerprint: str


def parse_http_date(s: str | None) -> datetime | None:
    if not s:
        return None
    try:
        return parsedate_to_datetime(s)
    except Exception:
        return None


_RE_REMOTE = re.compile(r"\b(remote|anywhere|work from home)\b", re.I)
