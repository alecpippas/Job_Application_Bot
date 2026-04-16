from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from backend.core.embeddings import embed_texts
from backend.core.ids import new_id
from backend.core.qdrant_store import upsert_job_embedding, upsert_preference_embedding
from backend.core.settings import get_settings
from backend.discovery.connectors.ashby import fetch_ashby_jobs
from backend.discovery.connectors.generic import fetch_generic_careers_jobs
from backend.discovery.connectors.greenhouse import fetch_greenhouse_jobs
from backend.discovery.connectors.lever import fetch_lever_style_jobs
from backend.discovery.intent_schema import DiscoveryIntent, TargetCompany, parse_intent_dict
from backend.discovery.normalize import NormalizedJob
from backend.discovery.pacing import DomainPacingBlocked, acquire_domain_fetch_slot, domain_for_board
from backend.discovery.ranking import hybrid_scores
from backend.discovery.resolver import expand_targets_for_intent, resolve_target_to_boards
from backend.db.models import (
    DiscoveryRun,
    DiscoveryTarget,
    Job,
    JobPreferences,
    JobRanking,
    JobSource,
    ResolvedBoard,
)

logger = logging.getLogger(__name__)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def check_discovery_cooldown(db: Session) -> None:
    """Between-run cooldown from persisted discovery_runs (survives process restarts)."""
    s = get_settings()
    last_fin = db.execute(
        select(func.max(DiscoveryRun.finished_at)).where(
            DiscoveryRun.finished_at.isnot(None),
            DiscoveryRun.status.in_(("completed", "failed", "cancelled")),
        )
    ).scalar_one_or_none()
    if last_fin is None:
        return
    delta = (_utcnow() - last_fin).total_seconds()
    if delta < s.discovery_cooldown_seconds:
        from backend.core.exceptions import ApiError

        raise ApiError(
            "RATE_LIMIT_DISCOVERY_COOLDOWN",
            "Discovery cooldown active; try again later.",
            http_status=429,
        )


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


def _board_fetch_key(vendor: str, params: dict) -> str:
    return f"{vendor}:{json.dumps(params, sort_keys=True, default=str)}"


def _matches_intent_remote(nj: NormalizedJob, intent: DiscoveryIntent) -> bool:
    rp = intent.remote_preference
    if rp == "any":
        return True
    if rp == "remote":
        return nj.is_remote
    if rp == "onsite":
        return not nj.is_remote
    return True


async def collect_normalized_jobs_for_boards(
    db: Session | None,
    boards: list[tuple[str, dict]],
    *,
    max_jobs_per_board: int,
    max_jobs_total: int | None,
) -> tuple[list[NormalizedJob], int]:
    """Fetch jobs from resolved (vendor, connector_params_json) pairs."""
    raw: list[NormalizedJob] = []
    boards_touched = 0
    for vendor, params in boards:
        if max_jobs_total is not None and len(raw) >= max_jobs_total:
            break
        cap = max_jobs_per_board
        if max_jobs_total is not None:
            cap = min(cap, max(0, max_jobs_total - len(raw)))
        if cap <= 0:
            break
        boards_touched += 1
        chunk: list[NormalizedJob] = []
        dom = domain_for_board(vendor, params)
        if db is not None and dom:
            acquire_domain_fetch_slot(db, dom)
        try:
            v = vendor.lower()
            if v == "greenhouse":
                chunk = await fetch_greenhouse_jobs(str(params.get("board_token") or ""))
            elif v == "ashby":
                chunk = await fetch_ashby_jobs(str(params.get("org_slug") or ""))
            elif v == "lever":
                url = str(params.get("careers_url") or params.get("company_page_url") or "")
                chunk = await fetch_lever_style_jobs(url)
            elif v == "generic":
                url = str(params.get("careers_url") or "")
                chunk = await fetch_generic_careers_jobs(url)
            else:
                logger.warning("unknown discovery vendor %s", vendor)
        except Exception:
            logger.exception("connector fetch failed vendor=%s", vendor)
            continue
        raw.extend(chunk[:cap])
    return raw, boards_touched


async def collect_normalized_jobs(
    db: Session | None,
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
        if db is not None:
            acquire_domain_fetch_slot(db, "boards-api.greenhouse.io")
        try:
            raw.extend(await fetch_greenhouse_jobs(settings.discovery_greenhouse_board_token))
        except Exception:
            logger.exception("greenhouse fetch failed")
            raise
    if allow("ashby") and settings.discovery_ashby_org_slug:
        source_count += 1
        if db is not None:
            acquire_domain_fetch_slot(db, "jobs.ashbyhq.com")
        try:
            raw.extend(await fetch_ashby_jobs(settings.discovery_ashby_org_slug))
        except Exception:
            logger.exception("ashby fetch failed")
            raise
    if allow("lever") and settings.discovery_enable_lever and settings.discovery_lever_company_page_url:
        source_count += 1
        dom = domain_for_board("lever", {"careers_url": settings.discovery_lever_company_page_url})
        if db is not None and dom:
            acquire_domain_fetch_slot(db, dom)
        try:
            raw.extend(await fetch_lever_style_jobs(settings.discovery_lever_company_page_url))
        except Exception:
            logger.exception("lever fetch failed")
    if allow("generic") and settings.discovery_enable_generic_scraper and settings.discovery_generic_careers_url:
        source_count += 1
        dom = domain_for_board("generic", {"careers_url": settings.discovery_generic_careers_url})
        if db is not None and dom:
            acquire_domain_fetch_slot(db, dom)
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


async def _run_intent_discovery(
    db: Session,
    *,
    run_id: str,
    profile_id: str,
    intent: DiscoveryIntent,
    dry_run: bool,
) -> None:
    settings = get_settings()
    serp_key = settings.serpapi_api_key
    allow_generic = settings.discovery_enable_generic_scraper

    dr = db.get(DiscoveryRun, run_id)
    if not dr:
        return
    dr.status = "running"
    dr.phase = "resolve"
    dr.sub_phase = "enumerate"
    dr.resolution_strategy = intent.resolution_strategy
    dr.started_at = dr.started_at or _utcnow()
    dr.updated_at = _utcnow()
    db.commit()

    targets, expand_err = expand_targets_for_intent(intent, serpapi_key=serp_key)
    if expand_err:
        dr = db.get(DiscoveryRun, run_id)
        if dr:
            dr.status = "failed"
            dr.phase = "failed"
            dr.sub_phase = None
            dr.error_code = expand_err
            dr.finished_at = _utcnow()
            dr.updated_at = _utcnow()
            db.commit()
        return

    if not targets:
        dr = db.get(DiscoveryRun, run_id)
        if dr:
            dr.status = "failed"
            dr.phase = "failed"
            dr.error_code = "DISCOVERY_INTENT_INVALID"
            dr.finished_at = _utcnow()
            dr.updated_at = _utcnow()
            db.commit()
        return

    dr = db.get(DiscoveryRun, run_id)
    if not dr:
        return
    dr.companies_targeted = len(targets)
    dr.sub_phase = "careers_ats"
    dr.updated_at = _utcnow()
    db.commit()

    target_rows: list[tuple[DiscoveryTarget, TargetCompany]] = []
    for i, tc in enumerate(targets):
        name = (tc.name or tc.domain or "unknown")[:512]
        dom = (tc.domain or "")[:256] or None
        dt = DiscoveryTarget(
            id=new_id("disc_tgt"),
            discovery_run_id=run_id,
            company_name=name,
            status="pending",
            domain_guess=dom,
            careers_url_resolved=None,
            priority=i,
            error_code=None,
            created_at=_utcnow(),
            updated_at=_utcnow(),
        )
        db.add(dt)
        target_rows.append((dt, tc))
    db.commit()

    companies_resolved = 0
    companies_failed = 0
    robots_denied = 0
    fetch_boards: list[tuple[str, dict]] = []
    seen_keys: set[str] = set()

    for dt, tc in target_rows:
        boards, err = resolve_target_to_boards(
            tc,
            intent,
            serpapi_key=serp_key,
            allow_generic_fallback=allow_generic,
        )
        dt.updated_at = _utcnow()
        if err == "DISCOVERY_ROBOTS_DENIED":
            robots_denied += 1
        if not boards:
            dt.status = "failed"
            dt.error_code = err or "DISCOVERY_TARGET_RESOLUTION_FAILED"
            companies_failed += 1
            db.commit()
            continue

        dt.status = "resolved"
        dt.careers_url_resolved = (boards[0].careers_url or "")[:4096] or None
        companies_resolved += 1

        for b in boards:
            key = _board_fetch_key(b.vendor, b.connector_params_json)
            if key in seen_keys:
                continue
            seen_keys.add(key)
            fetch_boards.append((b.vendor, b.connector_params_json))
            rb = ResolvedBoard(
                id=new_id("disc_board"),
                discovery_run_id=run_id,
                discovery_target_id=dt.id,
                vendor=b.vendor[:64],
                connector_params_json=b.connector_params_json,
                status="resolved",
                careers_url=(b.careers_url or "")[:4096] if b.careers_url else None,
                source_url=(b.source_url or "")[:4096] if b.source_url else None,
                confidence=b.confidence,
                error_code=None,
                created_at=_utcnow(),
                updated_at=_utcnow(),
            )
            db.add(rb)
        db.commit()

    dr = db.get(DiscoveryRun, run_id)
    if not dr:
        return
    dr.companies_resolved = companies_resolved
    dr.companies_failed = companies_failed
    dr.robots_denied_count = robots_denied
    dr.boards_resolved = len(fetch_boards)
    dr.source_count = len(fetch_boards)
    dr.updated_at = _utcnow()
    db.commit()

    if not fetch_boards:
        dr = db.get(DiscoveryRun, run_id)
        if dr:
            dr.status = "failed"
            dr.phase = "failed"
            dr.sub_phase = None
            dr.error_code = "DISCOVERY_SOURCE_UNAVAILABLE"
            dr.finished_at = _utcnow()
            dr.updated_at = _utcnow()
            db.commit()
        return

    dr = db.get(DiscoveryRun, run_id)
    if not dr:
        return
    dr.phase = "fetch"
    dr.sub_phase = None
    dr.updated_at = _utcnow()
    db.commit()

    try:
        jobs_norm, _ = await collect_normalized_jobs_for_boards(
            db,
            fetch_boards,
            max_jobs_per_board=intent.max_jobs_per_board,
            max_jobs_total=intent.max_jobs_total,
        )
    except DomainPacingBlocked:
        dr = db.get(DiscoveryRun, run_id)
        if dr:
            dr.status = "failed"
            dr.phase = "failed"
            dr.error_code = "RATE_LIMIT_DOMAIN_THROTTLED"
            dr.finished_at = _utcnow()
            dr.updated_at = _utcnow()
            db.commit()
        logger.warning(
            "discovery fetch throttled by domain pacing run_id=%s",
            run_id,
        )
        return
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

    jobs_norm = [nj for nj in jobs_norm if _matches_intent_remote(nj, intent)]

    dr = db.get(DiscoveryRun, run_id)
    if not dr:
        return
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


async def execute_discovery_pipeline(
    db: Session,
    *,
    run_id: str,
    profile_id: str,
    dry_run: bool,
    intent_snapshot_json: dict | None = None,
    sources: list[str] | None = None,
    max_jobs: int | None = None,
) -> None:
    """Background discovery: intent-driven resolution + fetch, or legacy env-based connectors."""
    dr = db.get(DiscoveryRun, run_id)
    if not dr:
        return

    if intent_snapshot_json:
        try:
            intent = parse_intent_dict(intent_snapshot_json)
        except Exception:
            dr.status = "failed"
            dr.phase = "failed"
            dr.error_code = "DISCOVERY_INTENT_INVALID"
            dr.finished_at = _utcnow()
            dr.updated_at = _utcnow()
            db.commit()
            return
        await _run_intent_discovery(db, run_id=run_id, profile_id=profile_id, intent=intent, dry_run=dry_run)
        return

    dr.status = "running"
    dr.phase = "fetch"
    dr.started_at = dr.started_at or _utcnow()
    dr.updated_at = _utcnow()
    db.commit()

    try:
        jobs_norm, source_count = await collect_normalized_jobs(db, sources=sources, max_jobs=max_jobs)
    except DomainPacingBlocked:
        dr = db.get(DiscoveryRun, run_id)
        if dr:
            dr.status = "failed"
            dr.phase = "failed"
            dr.error_code = "RATE_LIMIT_DOMAIN_THROTTLED"
            dr.finished_at = _utcnow()
            dr.updated_at = _utcnow()
            db.commit()
        logger.warning("legacy discovery fetch throttled by domain pacing run_id=%s", run_id)
        return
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
