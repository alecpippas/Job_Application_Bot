from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from html import unescape

import httpx
from bs4 import BeautifulSoup

from backend.discovery.normalize import NormalizedJob, canonicalize_url, compute_fingerprint


async def fetch_lever_style_jobs(page_url: str) -> list[NormalizedJob]:
    """Best-effort Lever-style listing: scrape posting URLs from HTML or embedded JSON."""
    if not page_url:
        return []
    async with httpx.AsyncClient(timeout=60.0, follow_redirects=True) as client:
        r = await client.get(page_url)
        r.raise_for_status()
        html = r.text
    soup = BeautifulSoup(html, "html.parser")
    company = (soup.title.string or "Company").strip() if soup.title else "Company"
    urls: list[str] = []
    # JSON-LD job postings
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(script.string or "{}")
        except Exception:
            continue
        items = data if isinstance(data, list) else [data]
        for item in items:
            if isinstance(item, dict) and item.get("@type") == "JobPosting":
                u = item.get("url")
                if isinstance(u, str):
                    urls.append(u)
        if urls:
            break
    # data-posting attributes
    if not urls:
        for tag in soup.find_all(attrs={"data-qa": re.compile("posting", re.I)}):
            href = tag.get("href") if hasattr(tag, "get") else None
            if href:
                urls.append(href)
    # /jobs/ links
    if not urls:
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if "/jobs/" in href or "lever.co" in href:
                if href.startswith("/"):
                    from urllib.parse import urljoin

                    href = urljoin(page_url, href)
                urls.append(href)
    seen: set[str] = set()
    out: list[NormalizedJob] = []
    for u in urls:
        u = canonicalize_url(u)
        if u in seen:
            continue
        seen.add(u)
        title = "Untitled"
        m = re.search(r"/jobs/([^/?#]+)", u)
        if m:
            title = unescape(m.group(1).replace("-", " ").title())
        fp = compute_fingerprint(company, title, u)
        out.append(
            NormalizedJob(
                source="lever",
                source_id=u,
                source_account_key=page_url[:512],
                canonical_url=u,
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
    return out[:50]
