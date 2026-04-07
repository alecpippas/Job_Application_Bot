from __future__ import annotations

from datetime import datetime, timezone

import httpx

from backend.discovery.normalize import NormalizedJob, canonicalize_url, compute_fingerprint, parse_http_date


async def fetch_greenhouse_jobs(board_token: str) -> list[NormalizedJob]:
    if not board_token:
        return []
    url = f"https://boards-api.greenhouse.io/v1/boards/{board_token}/jobs?content=true"
    async with httpx.AsyncClient(timeout=60.0) as client:
        r = await client.get(url)
        r.raise_for_status()
        data = r.json()
    out: list[NormalizedJob] = []
    for j in data.get("jobs") or []:
        jid = str(j.get("id") or "")
        title = (j.get("title") or "").strip() or "Untitled"
        abs_url = (j.get("absolute_url") or "").strip()
        if not abs_url:
            continue
        company = (data.get("name") or "Unknown").strip()
        loc_parts = []
        for off in j.get("offices") or []:
            if off.get("name"):
                loc_parts.append(off["name"])
        location_text = ", ".join(loc_parts) if loc_parts else ""
        desc = (j.get("content") or j.get("internal_content") or "") or ""
        if isinstance(desc, str) and len(desc) > 200_000:
            desc = desc[:200_000]
        updated = j.get("updated_at") or j.get("first_published")
        posted: datetime | None = None
        if isinstance(updated, str):
            try:
                posted = datetime.fromisoformat(updated.replace("Z", "+00:00"))
            except Exception:
                posted = parse_http_date(updated)
        if posted is None:
            posted = datetime.now(timezone.utc)
        cu = canonicalize_url(abs_url)
        fp = compute_fingerprint(company, title, cu)
        out.append(
            NormalizedJob(
                source="greenhouse",
                source_id=jid,
                source_account_key=board_token,
                canonical_url=cu,
                title=title,
                company_name=company,
                location_text=location_text,
                is_remote="remote" in location_text.lower(),
                employment_type="full_time",
                description_text=desc if isinstance(desc, str) else "",
                posted_at=posted,
                fingerprint=fp,
            )
        )
    return out
