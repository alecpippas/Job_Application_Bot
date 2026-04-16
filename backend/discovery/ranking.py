from __future__ import annotations

import math
from datetime import datetime, timezone

from backend.db.models import Job, JobPreferences


def _token_overlap_score(text: str, keywords: list[str]) -> float:
    t = text.lower()
    if not keywords:
        return 0.0
    hits = sum(1 for k in keywords if k.lower().strip() and k.lower() in t)
    return min(1.0, hits / max(3, len(keywords)))


def _location_score(job_loc: str, preferred: list[str]) -> float:
    if not preferred:
        return 0.5
    jl = job_loc.lower()
    for p in preferred:
        if p.lower().strip() and p.lower() in jl:
            return 1.0
    return 0.2


def _remote_score(is_remote: bool, pref: str) -> float:
    """API + DB may use `remote`/`onsite` (contract) or legacy `remote_only`/`onsite_only`."""
    pref = (pref or "any").lower()
    if pref == "any":
        return 0.7
    if pref in ("remote", "remote_only"):
        return 1.0 if is_remote else 0.0
    if pref in ("onsite", "onsite_only"):
        return 0.0 if is_remote else 1.0
    return 0.5


def _recency_score(posted_at: datetime | None) -> float:
    now = datetime.now(timezone.utc)
    if posted_at is None:
        return 0.5
    if posted_at.tzinfo is None:
        posted_at = posted_at.replace(tzinfo=timezone.utc)
    days = (now - posted_at).total_seconds() / 86400.0
    # decay: 1 at 0 days, ~0.2 at 60 days
    return max(0.0, min(1.0, math.exp(-days / 30.0)))


def _penalty(title: str, desc: str, exclude: list[str]) -> float:
    blob = f"{title} {desc}".lower()
    hits = sum(1 for e in exclude if e and e.lower() in blob)
    return min(1.0, hits * 0.25)


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0 or nb == 0:
        return 0.0
    return max(-1.0, min(1.0, dot / (na * nb)))


def hybrid_scores(
    job: Job,
    prefs: JobPreferences,
    job_embedding: list[float] | None,
    preference_embedding: list[float] | None,
) -> tuple[float, float, float, float, float, float, str]:
    titles = prefs.preferred_titles_json or []
    if isinstance(titles, list):
        title_keywords = [str(x) for x in titles]
    else:
        title_keywords = []
    locs = prefs.preferred_locations_json or []
    if not isinstance(locs, list):
        locs = []
    exclude = prefs.exclude_keywords_json or []
    if not isinstance(exclude, list):
        exclude = []
    include = prefs.include_keywords_json or []
    if not isinstance(include, list):
        include = []

    st = _token_overlap_score(job.title + " " + job.description_text[:2000], title_keywords + [str(x) for x in include])
    sl = _location_score(job.location_text, [str(x) for x in locs])
    sr = _remote_score(job.is_remote, prefs.remote_preference)
    srec = _recency_score(job.posted_at)
    pen = _penalty(job.title, job.description_text, [str(x) for x in exclude])
    sem = 0.0
    if job_embedding and preference_embedding:
        sem = (cosine_similarity(job_embedding, preference_embedding) + 1.0) / 2.0

    # Weighted total (tunable)
    total = (
        0.28 * st
        + 0.28 * sem
        + 0.12 * sl
        + 0.12 * sr
        + 0.12 * srec
        - 0.15 * pen
    )
    total = max(0.0, min(1.0, total))
    reason = f"title={st:.2f} sem={sem:.2f} loc={sl:.2f} remote={sr:.2f} rec={srec:.2f} pen={pen:.2f}"
    return total, st, sem, sl, srec, pen, reason
