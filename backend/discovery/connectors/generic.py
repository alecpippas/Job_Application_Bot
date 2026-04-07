from __future__ import annotations

import re
from datetime import datetime, timezone
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup

from backend.discovery.normalize import NormalizedJob, canonicalize_url, compute_fingerprint


async def fetch_generic_careers_jobs(careers_url: str) -> list[NormalizedJob]:
    """Static HTML fallback: collect job-like links from a careers page."""
    if not careers_url:
        return []
    async with httpx.AsyncClient(timeout=60.0, follow_redirects=True) as client:
        r = await client.get(careers_url)
        r.raise_for_status()
        html = r.text
    soup = BeautifulSoup(html, "html.parser")
    company = (soup.title.string or "Company").strip() if soup.title else "Company"
    base = careers_url.rsplit("/", 1)[0]
    urls: list[str] = []
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        full = urljoin(careers_url, href)
        if not any(x in full.lower() for x in ("/job", "/jobs", "/careers/", "greenhouse", "lever", "ashby")):
            continue
        if "http" not in full:
            continue
        urls.append(full)
    # de-dupe preserve order
    seen: set[str] = set()
    uniq: list[str] = []
    for u in urls:
        if u not in seen:
            seen.add(u)
            uniq.append(u)
    out: list[NormalizedJob] = []
    for u in uniq[:40]:
        cu = canonicalize_url(u)
        title = "Job posting"
        text = ""
        for a in soup.find_all("a", href=True):
            if canonicalize_url(urljoin(careers_url, a["href"])) == cu:
                text = (a.get_text() or "").strip()
                break
        if text:
            title = text[:1024]
        else:
            m = re.search(r"/([^/]+)/?$", u)
            if m:
                title = m.group(1).replace("-", " ").title()[:1024]
        fp = compute_fingerprint(company, title, cu)
        out.append(
            NormalizedJob(
                source="generic",
                source_id=cu,
                source_account_key=careers_url[:512],
                canonical_url=cu,
                title=title,
                company_name=company[:255],
                location_text="",
                is_remote=False,
                employment_type="full_time",
                description_text="",
                posted_at=datetime.now(timezone.utc),
                fingerprint=fp,
            )
        )
    return out
