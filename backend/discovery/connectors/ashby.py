from __future__ import annotations

from datetime import datetime, timezone

import httpx

from backend.discovery.normalize import NormalizedJob, canonicalize_url, compute_fingerprint


async def fetch_ashby_jobs(org_slug: str) -> list[NormalizedJob]:
    if not org_slug:
        return []
    url = f"https://api.ashbyhq.com/posting-api/job-board/{org_slug}"
    async with httpx.AsyncClient(timeout=60.0) as client:
        r = await client.get(url)
        r.raise_for_status()
        data = r.json()
    org = (data.get("organization") or {}).get("name") or org_slug
    out: list[NormalizedJob] = []
    for j in data.get("jobs") or []:
        jid = str(j.get("id") or j.get("reqId") or "")
        title = (j.get("title") or "").strip() or "Untitled"
        job_url = (j.get("jobUrl") or "").strip()
        if not job_url:
            continue
        loc = (j.get("locationName") or "").strip()
        desc = (j.get("descriptionHtml") or j.get("descriptionPlain") or "") or ""
        if isinstance(desc, str) and len(desc) > 200_000:
            desc = desc[:200_000]
        pub = j.get("publishedDate")
        posted: datetime | None = None
        if isinstance(pub, str):
            try:
                posted = datetime.fromisoformat(pub.replace("Z", "+00:00"))
            except Exception:
                posted = None
        if posted is None:
            posted = datetime.now(timezone.utc)
        cu = canonicalize_url(job_url)
        fp = compute_fingerprint(org, title, cu)
        is_remote = "remote" in (loc + title).lower()
        out.append(
            NormalizedJob(
                source="ashby",
                source_id=jid or cu,
                source_account_key=org_slug,
                canonical_url=cu,
                title=title,
                company_name=org,
                location_text=loc,
                is_remote=is_remote,
                employment_type="full_time",
                description_text=desc if isinstance(desc, str) else "",
                posted_at=posted,
                fingerprint=fp,
            )
        )
    return out
