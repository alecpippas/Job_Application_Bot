from __future__ import annotations

import logging
from datetime import datetime, timezone

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from backend.core.embeddings import embed_texts
from backend.core.ids import new_id
from backend.core.qdrant_store import upsert_job_embedding, upsert_preference_embedding
from backend.core.settings import get_settings
from backend.discovery.connectors.ashby import fetch_ashby_jobs
from backend.discovery.connectors.generic import fetch_generic_careers_jobs
from backend.discovery.connectors.greenhouse import fetch_greenhouse_jobs
from backend.discovery.connectors.lever import fetch_lever_style_jobs
from backend.discovery.normalize import NormalizedJob
from backend.discovery.ranking import hybrid_scores
from backend.db.models import DiscoveryRun, Job, JobPreferences, JobRanking, JobSource

logger = logging.getLogger(__name__)

_last_discovery_finished_at: datetime | None = None


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def check_discovery_cooldown() -> None:
    global _last_discovery_finished_at
    s = get_settings()
    if _last_discovery_finished_at is None:
        return
    delta = (_utcnow() - _last_discovery_finished_at).total_seconds()
    if delta < s.discovery_cooldown_seconds:
        from backend.core.exceptions import ApiError

        raise ApiError(
            "RATE_LIMIT_DISCOVERY_COOLDOWN",
            "Discovery cooldown active; try again later.",
            http_status=429,
        )


def record_discovery_complete() -> None:
    global _last_discovery_finished_at
    _last_discovery_finished_at = _utcnow()


def _get_or_create_source(db: Session, nj: NormalizedJob) -> JobSource:
    org_id = (nj.source_account_key or "default")[:256]
    q = select(JobSource).where(
        JobSource.source == nj.source,
        JobSource.source_org_id == org_id,
    )
    row = db.execute(q).scalars().first()
    if row:
        return row
    js = JobSource(
        id=new_id("job_src"),
        source=nj.source,
        source_org_id=org_id,
        source_org_name=nj.company_name[:512],
        source_base_url=nj.canonical_url[:2048],
        created_at=_utcnow(),
        updated_at=_utcnow(),
    )
    db.add(js)
    db.flush()
    return js


def _upsert_normalized_job(db: Session, nj: NormalizedJob) -> tuple[Job, bool]:
    existing = db.execute(select(Job).where(Job.fingerprint == nj.fingerprint)).scalars().first()
    js = _get_or_create_source(db, nj)
    if existing:
        existing.title = nj.title[:1024]
        existing.company_name = nj.company_name[:512]
        existing.location_text = nj.location_text[:1024]
        existing.is_remote = nj.is_remote
        existing.description_text = nj.description_text
        existing.posted_at = nj.posted_at
        existing.updated_at = _utcnow()
        existing.canonical_url = nj.canonical_url[:4096]
        return existing, False
    job = Job(
        id=new_id("job"),
        job_source_id=js.id,
        canonical_url=nj.canonical_url[:4096],
        title=nj.title[:1024],
        company_name=nj.company_name[:512],
        location_text=nj.location_text[:1024],
        is_remote=nj.is_remote,
        employment_type=nj.employment_type[:64],
        description_text=nj.description_text,
        posted_at=nj.posted_at,
        discovered_at=_utcnow(),
        source=nj.source,
        source_id=nj.source_id[:512],
        raw_payload_artifact_ref=None,
        fingerprint=nj.fingerprint,
        status="discovered",
        created_at=_utcnow(),
        updated_at=_utcnow(),
    )
    db.add(job)
    db.flush()
    return job, True


async def collect_normalized_jobs(
    *,
    sources: list[str] | None,
    max_jobs: int | None,
) -> tuple[list[NormalizedJob], int]:
    settings = get_settings()
    raw: list[NormalizedJob] = []
    source_count = 0

    want = {s.lower() for s in sources} if sources else None

    def allow(name: str) -> bool:
        return want is None or name in want

    if allow("greenhouse") and settings.discovery_greenhouse_board_token:
        source_count += 1
        try:
            raw.extend(await fetch_greenhouse_jobs(settings.discovery_greenhouse_board_token))
        except Exception:
            logger.exception("greenhouse fetch failed")
            raise
    if allow("ashby") and settings.discovery_ashby_org_slug:
        source_count += 1
        try:
            raw.extend(await fetch_ashby_jobs(settings.discovery_ashby_org_slug))
        except Exception:
            logger.exception("ashby fetch failed")
            raise
    if allow("lever") and settings.discovery_enable_lever and settings.discovery_lever_company_page_url:
        source_count += 1
        try:
            raw.extend(await fetch_lever_style_jobs(settings.discovery_lever_company_page_url))
        except Exception:
            logger.exception("lever fetch failed")
    if allow("generic") and settings.discovery_enable_generic_scraper and settings.discovery_generic_careers_url:
        source_count += 1
        try:
            raw.extend(await fetch_generic_careers_jobs(settings.discovery_generic_careers_url))
        except Exception:
            logger.exception("generic fetch failed")

    if source_count == 0:
        from backend.core.exceptions import ApiError

        raise ApiError(
            "DISCOVERY_SOURCE_UNAVAILABLE",
            "No discovery sources are configured or enabled.",
            http_status=503,
        )

    if max_jobs is not None:
        raw = raw[: max(0, max_jobs)]

    return raw, source_count


def _embed_jobs_safe(job_rows: list[Job]) -> dict[str, list[float]]:
    settings = get_settings()
    if not settings.openai_api_key or not job_rows:
        return {}
    texts = []
    ids: list[str] = []
    for j in job_rows:
        blob = f"{j.title}\n{j.company_name}\n{j.description_text[:8000]}"
        texts.append(blob)
        ids.append(j.id)
    try:
        vectors = embed_texts(texts)
    except Exception as e:
        logger.warning("embedding failed: %s", e)
        return {}
    return dict(zip(ids, vectors, strict=True))


def _embed_prefs_safe(prefs: JobPreferences) -> list[float] | None:
    settings = get_settings()
    if not settings.openai_api_key:
        return None
    titles = prefs.preferred_titles_json or []
    locs = prefs.preferred_locations_json or []
    blob = " ".join(str(x) for x in titles) + "\n" + " ".join(str(x) for x in locs)
    try:
        return embed_texts([blob])[0]
    except Exception as e:
        logger.warning("preference embedding failed: %s", e)
        return None


def _qdrant_safe_job(job_id: str, vector: list[float], payload: dict) -> None:
    try:
        upsert_job_embedding(job_id, vector, {**payload, "job_id": job_id})
    except Exception as e:
        logger.warning("qdrant upsert failed for job %s: %s", job_id, e)


def _qdrant_safe_pref(profile_id: str, vector: list[float]) -> None:
    try:
        upsert_preference_embedding(profile_id, vector, {"profile_id": profile_id})
    except Exception as e:
        logger.warning("qdrant preference upsert failed: %s", e)


async def execute_discovery_pipeline(
    db: Session,
    *,
    run_id: str,
    profile_id: str,
    sources: list[str] | None,
    max_jobs: int | None,
    dry_run: bool,
) -> None:
    """Background discovery: fetch, normalize, rank, embed (async fetch + sync SQL)."""
    dr = db.get(DiscoveryRun, run_id)
    if not dr:
        return
    dr.status = "running"
    dr.phase = "fetch"
    dr.started_at = dr.started_at or _utcnow()
    dr.updated_at = _utcnow()
    db.commit()

    try:
        jobs_norm, source_count = await collect_normalized_jobs(sources=sources, max_jobs=max_jobs)
    except Exception:
        dr = db.get(DiscoveryRun, run_id)
        if dr:
            dr.status = "failed"
            dr.phase = "failed"
            dr.error_code = "DISCOVERY_SOURCE_UNAVAILABLE"
            dr.finished_at = _utcnow()
            dr.updated_at = _utcnow()
            db.commit()
        raise

    dr = db.get(DiscoveryRun, run_id)
    if not dr:
        return
    dr.source_count = source_count
    dr.phase = "normalize"
    dr.jobs_seen = len(jobs_norm)
    dr.updated_at = _utcnow()
    db.commit()

    if dry_run:
        dr = db.get(DiscoveryRun, run_id)
        if dr:
            dr.status = "completed"
            dr.phase = "completed"
            dr.finished_at = _utcnow()
            dr.updated_at = _utcnow()
            db.commit()
        record_discovery_complete()
        return

    created = 0
    updated = 0
    job_rows: list[Job] = []
    for nj in jobs_norm:
        job, was_created = _upsert_normalized_job(db, nj)
        job_rows.append(job)
        if was_created:
            created += 1
        else:
            updated += 1
    dr = db.get(DiscoveryRun, run_id)
    if dr:
        dr.jobs_created = created
        dr.jobs_updated = updated
        dr.phase = "rank"
        dr.updated_at = _utcnow()
        db.commit()

    prefs = db.execute(select(JobPreferences).where(JobPreferences.profile_id == profile_id)).scalars().first()
    if not prefs:
        dr = db.get(DiscoveryRun, run_id)
        if dr:
            dr.status = "failed"
            dr.error_code = "DISCOVERY_NORMALIZATION_FAILED"
            dr.phase = "failed"
            dr.finished_at = _utcnow()
            dr.updated_at = _utcnow()
            db.commit()
        return

    pref_vec = _embed_prefs_safe(prefs)
    job_vecs = _embed_jobs_safe(job_rows)
    if pref_vec:
        _qdrant_safe_pref(profile_id, pref_vec)

    ranked_at = _utcnow()
    jids = [j.id for j in job_rows]
    if jids:
        db.execute(
            delete(JobRanking).where(
                JobRanking.profile_id == profile_id,
                JobRanking.job_id.in_(jids),
            )
        )

    for job in sorted(job_rows, key=lambda j: j.title):
        jv = job_vecs.get(job.id)
        total, st, sem, sl, srec, pen, reason = hybrid_scores(job, prefs, jv, pref_vec)
        jr = JobRanking(
            id=new_id("rank"),
            job_id=job.id,
            profile_id=profile_id,
            score_total=total,
            score_title=st,
            score_semantic=sem,
            score_location=sl,
            score_recency=srec,
            score_penalty=pen,
            reason_summary=reason[:2048],
            ranked_at=ranked_at,
            created_at=_utcnow(),
            updated_at=_utcnow(),
        )
        db.add(jr)
        if jv:
            _qdrant_safe_job(
                job.id,
                jv,
                {"title": job.title, "company": job.company_name},
            )

    dr = db.get(DiscoveryRun, run_id)
    if dr:
        dr.phase = "completed"
        dr.status = "completed"
        dr.finished_at = _utcnow()
        dr.updated_at = _utcnow()
        db.commit()
    record_discovery_complete()
