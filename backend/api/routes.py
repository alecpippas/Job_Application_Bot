from __future__ import annotations

import json
import logging
import re
import time
from datetime import datetime, timezone
from typing import Any

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Body,
    File,
    Form,
    Query,
    Request,
    UploadFile,
)
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from backend.api.deps import DbSession, ProfileDep, RequestId, SettingsDep
from backend.api.envelope import decode_cursor, encode_cursor, error_envelope, success_envelope
from backend.core.config_loader import load_portal_accounts_config
from backend.core.exceptions import ApiError
from backend.core.ids import new_id
from backend.discovery.intent_schema import parse_intent_dict, redact_intent_for_snapshot
from backend.discovery.pipeline import check_discovery_cooldown, execute_discovery_pipeline
from backend.db.models import (
    AnswerBankEntry,
    Application,
    ApplicationRun,
    Artifact,
    CoverLetter,
    DiscoveryRun,
    Job,
    JobPreferences,
    JobRanking,
    ManualTask,
    Profile,
    Resume,
    ResumeVersion,
    RunEvent,
)
from backend.db.session import get_session_factory
from backend.storage.artifacts import artifact_absolute_path, ensure_artifact_dirs, save_uploaded_file

logger = logging.getLogger(__name__)

router = APIRouter()


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _profile_dict(p: Profile) -> dict[str, Any]:
    return {
        "id": p.id,
        "full_name": p.full_name,
        "email": p.email,
        "phone": p.phone,
        "location": {
            "city": p.location_city,
            "region": p.location_region,
            "country": p.location_country,
        },
        "linkedin_url": p.linkedin_url,
        "portfolio_url": p.portfolio_url,
        "work_authorization": p.work_authorization,
        "requires_sponsorship": p.requires_sponsorship,
        "created_at": p.created_at.isoformat().replace("+00:00", "Z"),
        "updated_at": p.updated_at.isoformat().replace("+00:00", "Z"),
    }


def _prefs_dict(pref: JobPreferences) -> dict[str, Any]:
    return {
        "id": pref.id,
        "profile_id": pref.profile_id,
        "preferred_titles": pref.preferred_titles_json or [],
        "preferred_locations": pref.preferred_locations_json or [],
        "remote_preference": pref.remote_preference,
        "employment_types": pref.employment_types_json or [],
        "salary_min": pref.salary_min,
        "salary_currency": pref.salary_currency,
        "include_keywords": pref.include_keywords_json or [],
        "exclude_keywords": pref.exclude_keywords_json or [],
        "updated_at": pref.updated_at.isoformat().replace("+00:00", "Z"),
    }


@router.get("/profile")
def get_profile(request: Request, db: DbSession, profile: ProfileDep, request_id: RequestId):
    return success_envelope(_profile_dict(profile), request_id)


class PatchProfileBody(BaseModel):
    full_name: str | None = None
    email: str | None = None
    phone: str | None = None
    location_city: str | None = None
    location_region: str | None = None
    location_country: str | None = None
    linkedin_url: str | None = None
    portfolio_url: str | None = None
    work_authorization: str | None = None
    requires_sponsorship: bool | None = None


@router.patch("/profile")
def patch_profile(
    request: Request,
    db: DbSession,
    profile: ProfileDep,
    request_id: RequestId,
    body: PatchProfileBody,
):
    data = body.model_dump(exclude_unset=True)
    if not data:
        return success_envelope(_profile_dict(profile), request_id)
    if "email" in data and data["email"]:
        if not re.match(r"^[^@]+@[^@]+\.[^@]+$", data["email"]):
            raise ApiError("VALIDATION_INVALID_FORMAT", "Invalid email", http_status=422)
    for k, v in data.items():
        setattr(profile, k, v)
    profile.updated_at = _utcnow()
    return success_envelope(_profile_dict(profile), request_id)


@router.get("/job-preferences")
def get_job_prefs(request: Request, db: DbSession, profile: ProfileDep, request_id: RequestId):
    pref = db.execute(select(JobPreferences).where(JobPreferences.profile_id == profile.id)).scalars().first()
    if not pref:
        raise ApiError("PREFERENCE_NOT_FOUND", "Job preferences missing", http_status=404)
    return success_envelope(_prefs_dict(pref), request_id)


class PatchPrefsBody(BaseModel):
    preferred_titles: list[str] | None = None
    preferred_locations: list[str] | None = None
    remote_preference: str | None = None
    employment_types: list[str] | None = None
    salary_min: float | None = None
    salary_currency: str | None = None
    include_keywords: list[str] | None = None
    exclude_keywords: list[str] | None = None


@router.patch("/job-preferences")
def patch_job_prefs(
    request: Request,
    db: DbSession,
    profile: ProfileDep,
    request_id: RequestId,
    body: PatchPrefsBody,
):
    pref = db.execute(select(JobPreferences).where(JobPreferences.profile_id == profile.id)).scalars().first()
    if not pref:
        raise ApiError("PREFERENCE_NOT_FOUND", "Job preferences missing", http_status=404)
    d = body.model_dump(exclude_unset=True)
    if "preferred_titles" in d:
        pref.preferred_titles_json = d["preferred_titles"]
    if "preferred_locations" in d:
        pref.preferred_locations_json = d["preferred_locations"]
    if "remote_preference" in d:
        rp = d["remote_preference"]
        if rp not in ("any", "remote_only", "onsite_only"):
            raise ApiError("VALIDATION_INVALID_ENUM", "Invalid remote_preference", http_status=422)
        pref.remote_preference = rp
    if "employment_types" in d:
        pref.employment_types_json = d["employment_types"]
    if "salary_min" in d:
        pref.salary_min = d["salary_min"]
    if "salary_currency" in d:
        pref.salary_currency = d["salary_currency"][:8]
    if "include_keywords" in d:
        pref.include_keywords_json = d["include_keywords"]
    if "exclude_keywords" in d:
        pref.exclude_keywords_json = d["exclude_keywords"]
    pref.updated_at = _utcnow()
    return success_envelope(_prefs_dict(pref), request_id)


@router.get("/portal-accounts/meta")
def portal_meta(
    request: Request,
    db: DbSession,
    settings: SettingsDep,
    request_id: RequestId,
    limit: int = Query(50, ge=1, le=200),
    cursor: str | None = None,
):
    try:
        cfg = load_portal_accounts_config(settings.config_dir)
    except ApiError:
        raise
    except Exception as e:
        logger.exception("portal config")
        raise ApiError("CONFIG_PARSE_ERROR", str(e), http_status=500) from e
    items = []
    for key, entry in cfg.portals.items():
        if not entry.enabled:
            continue
        items.append(
            {
                "id": f"portal_meta_cfg_{key}",
                "portal_key": key,
                "account_label": entry.account_label or "",
                "login_identifier_hint": entry.login_identifier_hint or "",
                "session_status": "unknown",
                "last_validated_at": None,
                "session_artifact_ref": None,
            }
        )
    off = decode_cursor(cursor)
    page = items[off : off + limit]
    next_off = off + limit
    has_more = next_off < len(items)
    return success_envelope(
        {
            "items": page,
            "next_cursor": encode_cursor(next_off) if has_more else None,
            "has_more": has_more,
        },
        request_id,
    )


def _resume_version_summary(rv: ResumeVersion) -> dict[str, Any]:
    return {
        "id": rv.id,
        "version_number": rv.version_number,
        "file_name": rv.file_name,
        "mime_type": rv.mime_type,
        "file_size_bytes": rv.file_size_bytes,
        "created_at": rv.created_at.isoformat().replace("+00:00", "Z"),
    }


@router.get("/resumes")
def list_resumes(
    request: Request,
    db: DbSession,
    profile: ProfileDep,
    request_id: RequestId,
    status: str | None = None,
    limit: int = Query(50, ge=1, le=200),
    cursor: str | None = None,
):
    q = select(Resume).where(Resume.profile_id == profile.id)
    if status:
        q = q.where(Resume.status == status)
    rows = db.execute(q).scalars().all()
    off = decode_cursor(cursor)
    page_rows = rows[off : off + limit]
    items = []
    for r in page_rows:
        latest = (
            db.execute(
                select(ResumeVersion)
                .where(ResumeVersion.resume_id == r.id)
                .order_by(ResumeVersion.version_number.desc())
            )
            .scalars()
            .first()
        )
        items.append(
            {
                "id": r.id,
                "name": r.name,
                "is_default": r.is_default,
                "latest_version": _resume_version_summary(latest) if latest else None,
                "status": r.status,
                "updated_at": r.updated_at.isoformat().replace("+00:00", "Z"),
            }
        )
    next_off = off + limit
    has_more = next_off < len(rows)
    return success_envelope(
        {
            "items": items,
            "next_cursor": encode_cursor(next_off) if has_more else None,
            "has_more": has_more,
        },
        request_id,
    )


def _validate_resume_mime(mime: str, name: str) -> None:
    ok = mime in (
        "application/pdf",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ) or name.lower().endswith((".pdf", ".docx"))
    if not ok:
        raise ApiError("VALIDATION_UNSUPPORTED_FILE_TYPE", "Only PDF or DOCX allowed", http_status=422)


@router.post("/resumes/upload")
async def upload_resume(
    request: Request,
    db: DbSession,
    profile: ProfileDep,
    request_id: RequestId,
    file: UploadFile = File(...),
    resume_name: str = Form(...),
    set_default: bool = Form(False),
):
    ensure_artifact_dirs()
    raw = await file.read()
    max_mb = 15
    if len(raw) > max_mb * 1024 * 1024:
        raise ApiError("VALIDATION_FILE_TOO_LARGE", f"Max {max_mb}MB", http_status=422)
    mime = file.content_type or "application/octet-stream"
    _validate_resume_mime(mime, file.filename or "")
    try:
        art = save_uploaded_file(
            db,
            file_bytes=raw,
            original_name=file.filename or "resume.bin",
            content_type=mime,
        )
    except OSError:
        raise ApiError("ARTIFACT_UPLOAD_FAILED", "Could not store file", http_status=500) from None

    resume = db.execute(select(Resume).where(Resume.profile_id == profile.id, Resume.name == resume_name)).scalars().first()
    if not resume:
        resume = Resume(
            id=new_id("resume"),
            profile_id=profile.id,
            name=resume_name,
            is_default=False,
            status="active",
            created_at=_utcnow(),
            updated_at=_utcnow(),
        )
        db.add(resume)
        db.flush()
    if set_default:
        for r in db.execute(select(Resume).where(Resume.profile_id == profile.id)).scalars().all():
            r.is_default = r.id == resume.id
            r.updated_at = _utcnow()
        resume.is_default = True

    ver_n = (
        db.execute(select(func.max(ResumeVersion.version_number)).where(ResumeVersion.resume_id == resume.id)).scalar()
        or 0
    ) + 1
    rv = ResumeVersion(
        id=new_id("resume_ver"),
        resume_id=resume.id,
        version_number=ver_n,
        artifact_id=art.id,
        artifact_path=art.storage_key,
        file_name=file.filename or "resume",
        mime_type=mime,
        file_size_bytes=len(raw),
        sha256=__import__("hashlib").sha256(raw).hexdigest(),
        parsed_text_ref=None,
        created_at=_utcnow(),
        updated_at=_utcnow(),
    )
    db.add(rv)
    resume.updated_at = _utcnow()
    return success_envelope(
        {
            "resume_id": resume.id,
            "resume_version": _resume_version_summary(rv),
        },
        request_id,
    )


class SelectVersionBody(BaseModel):
    resume_version_id: str = Field(..., min_length=1)


@router.post("/resumes/{resume_id}/select-version")
def select_resume_version(
    request: Request,
    db: DbSession,
    profile: ProfileDep,
    request_id: RequestId,
    resume_id: str,
    body: SelectVersionBody,
):
    resume = db.get(Resume, resume_id)
    if not resume or resume.profile_id != profile.id:
        raise ApiError("RESUME_NOT_FOUND", "Resume not found", http_status=404)
    rv = db.get(ResumeVersion, body.resume_version_id)
    if not rv or rv.resume_id != resume.id:
        raise ApiError("RESUME_VERSION_NOT_FOUND", "Version not found", http_status=404)
    for r in db.execute(select(Resume).where(Resume.profile_id == profile.id)).scalars().all():
        r.is_default = r.id == resume.id
        r.updated_at = _utcnow()
    return success_envelope({"resume_id": resume.id, "is_default": True}, request_id)


# --- cover letters & answer bank (abbreviated in same file) ---


@router.get("/cover-letters")
def list_cover_letters(
    request: Request,
    db: DbSession,
    profile: ProfileDep,
    request_id: RequestId,
    status: str | None = None,
    limit: int = Query(50, ge=1, le=200),
    cursor: str | None = None,
):
    q = select(CoverLetter).where(CoverLetter.profile_id == profile.id)
    if status:
        q = q.where(CoverLetter.status == status)
    rows = db.execute(q).scalars().all()
    off = decode_cursor(cursor)
    page = rows[off : off + limit]
    items = [
        {
            "id": c.id,
            "title": c.title,
            "body_markdown": c.body_markdown,
            "target_role_hint": c.target_role_hint,
            "target_company_hint": c.target_company_hint,
            "status": c.status,
            "updated_at": c.updated_at.isoformat().replace("+00:00", "Z"),
        }
        for c in page
    ]
    next_off = off + limit
    has_more = next_off < len(rows)
    return success_envelope(
        {"items": items, "next_cursor": encode_cursor(next_off) if has_more else None, "has_more": has_more},
        request_id,
    )


class CoverCreate(BaseModel):
    title: str
    body_markdown: str
    target_role_hint: str | None = None
    target_company_hint: str | None = None


@router.post("/cover-letters")
def create_cover(
    request: Request,
    db: DbSession,
    profile: ProfileDep,
    request_id: RequestId,
    body: CoverCreate,
):
    if not body.title.strip():
        raise ApiError("VALIDATION_REQUIRED_FIELD_MISSING", "title required", http_status=422)
    if len(body.body_markdown) > 200_000:
        raise ApiError("VALIDATION_MAX_LENGTH_EXCEEDED", "body too long", http_status=422)
    c = CoverLetter(
        id=new_id("cover"),
        profile_id=profile.id,
        title=body.title[:512],
        body_markdown=body.body_markdown,
        target_role_hint=(body.target_role_hint or "")[:512],
        target_company_hint=(body.target_company_hint or "")[:512],
        status="active",
        created_at=_utcnow(),
        updated_at=_utcnow(),
    )
    db.add(c)
    return success_envelope(
        {
            "id": c.id,
            "title": c.title,
            "body_markdown": c.body_markdown,
            "target_role_hint": c.target_role_hint,
            "target_company_hint": c.target_company_hint,
            "status": c.status,
            "updated_at": c.updated_at.isoformat().replace("+00:00", "Z"),
        },
        request_id,
    )


@router.get("/cover-letters/{cover_letter_id}")
def get_cover(
    request: Request,
    db: DbSession,
    profile: ProfileDep,
    request_id: RequestId,
    cover_letter_id: str,
):
    c = db.get(CoverLetter, cover_letter_id)
    if not c or c.profile_id != profile.id:
        raise ApiError("COVER_LETTER_NOT_FOUND", "Not found", http_status=404)
    return success_envelope(
        {
            "id": c.id,
            "title": c.title,
            "body_markdown": c.body_markdown,
            "target_role_hint": c.target_role_hint,
            "target_company_hint": c.target_company_hint,
            "status": c.status,
            "updated_at": c.updated_at.isoformat().replace("+00:00", "Z"),
        },
        request_id,
    )


@router.patch("/cover-letters/{cover_letter_id}")
def patch_cover(
    request: Request,
    db: DbSession,
    profile: ProfileDep,
    request_id: RequestId,
    cover_letter_id: str,
    body: CoverCreate,
):
    c = db.get(CoverLetter, cover_letter_id)
    if not c or c.profile_id != profile.id:
        raise ApiError("COVER_LETTER_NOT_FOUND", "Not found", http_status=404)
    c.title = body.title[:512]
    c.body_markdown = body.body_markdown
    if body.target_role_hint is not None:
        c.target_role_hint = body.target_role_hint[:512]
    if body.target_company_hint is not None:
        c.target_company_hint = body.target_company_hint[:512]
    c.updated_at = _utcnow()
    return success_envelope(
        {
            "id": c.id,
            "title": c.title,
            "body_markdown": c.body_markdown,
            "target_role_hint": c.target_role_hint,
            "target_company_hint": c.target_company_hint,
            "status": c.status,
            "updated_at": c.updated_at.isoformat().replace("+00:00", "Z"),
        },
        request_id,
    )


@router.delete("/cover-letters/{cover_letter_id}")
def delete_cover(
    request: Request,
    db: DbSession,
    profile: ProfileDep,
    request_id: RequestId,
    cover_letter_id: str,
):
    c = db.get(CoverLetter, cover_letter_id)
    if not c or c.profile_id != profile.id:
        raise ApiError("COVER_LETTER_NOT_FOUND", "Not found", http_status=404)
    if c.status == "archived":
        raise ApiError("VALIDATION_CONFLICT", "Already archived", http_status=409)
    c.status = "archived"
    c.updated_at = _utcnow()
    return success_envelope({"deleted": True}, request_id)


# --- answer bank ---


@router.get("/answer-bank")
def list_answers(
    request: Request,
    db: DbSession,
    profile: ProfileDep,
    request_id: RequestId,
    question_key: str | None = None,
    status: str | None = None,
    limit: int = Query(50, ge=1, le=200),
    cursor: str | None = None,
):
    q = select(AnswerBankEntry).where(AnswerBankEntry.profile_id == profile.id)
    if question_key:
        q = q.where(AnswerBankEntry.question_key == question_key)
    if status:
        q = q.where(AnswerBankEntry.status == status)
    rows = db.execute(q).scalars().all()
    off = decode_cursor(cursor)
    page = rows[off : off + limit]
    items = [
        {
            "id": a.id,
            "question_key": a.question_key,
            "question_text": a.question_text,
            "answer_text": a.answer_text,
            "answer_format": a.answer_format,
            "source": a.source,
            "confidence": a.confidence,
            "status": a.status,
            "updated_at": a.updated_at.isoformat().replace("+00:00", "Z"),
        }
        for a in page
    ]
    next_off = off + limit
    has_more = next_off < len(rows)
    return success_envelope(
        {"items": items, "next_cursor": encode_cursor(next_off) if has_more else None, "has_more": has_more},
        request_id,
    )


class AnswerCreate(BaseModel):
    question_key: str
    question_text: str
    answer_text: str
    answer_format: str | None = "plain"
    source: str | None = "user"
    confidence: float | None = None


@router.post("/answer-bank")
def create_answer(
    request: Request,
    db: DbSession,
    profile: ProfileDep,
    request_id: RequestId,
    body: AnswerCreate,
):
    if not body.question_key or not body.answer_text:
        raise ApiError("VALIDATION_REQUIRED_FIELD_MISSING", "Missing fields", http_status=422)
    dup = db.execute(
        select(AnswerBankEntry).where(
            AnswerBankEntry.profile_id == profile.id,
            AnswerBankEntry.question_key == body.question_key,
        )
    ).scalars().first()
    if dup:
        raise ApiError("ANSWER_DUPLICATE_QUESTION_KEY", "Duplicate key", http_status=409)
    a = AnswerBankEntry(
        id=new_id("answer"),
        profile_id=profile.id,
        question_key=body.question_key[:512],
        question_text=body.question_text,
        answer_text=body.answer_text,
        answer_format=(body.answer_format or "plain")[:64],
        source=(body.source or "user")[:64],
        confidence=body.confidence,
        status="active",
        created_at=_utcnow(),
        updated_at=_utcnow(),
    )
    db.add(a)
    return success_envelope(
        {
            "id": a.id,
            "question_key": a.question_key,
            "question_text": a.question_text,
            "answer_text": a.answer_text,
            "answer_format": a.answer_format,
            "source": a.source,
            "confidence": a.confidence,
            "status": a.status,
            "updated_at": a.updated_at.isoformat().replace("+00:00", "Z"),
        },
        request_id,
    )


@router.get("/answer-bank/{answer_id}")
def get_answer(
    request: Request,
    db: DbSession,
    profile: ProfileDep,
    request_id: RequestId,
    answer_id: str,
):
    a = db.get(AnswerBankEntry, answer_id)
    if not a or a.profile_id != profile.id:
        raise ApiError("ANSWER_NOT_FOUND", "Not found", http_status=404)
    return success_envelope(
        {
            "id": a.id,
            "question_key": a.question_key,
            "question_text": a.question_text,
            "answer_text": a.answer_text,
            "answer_format": a.answer_format,
            "source": a.source,
            "confidence": a.confidence,
            "status": a.status,
            "updated_at": a.updated_at.isoformat().replace("+00:00", "Z"),
        },
        request_id,
    )


@router.patch("/answer-bank/{answer_id}")
def patch_answer(
    request: Request,
    db: DbSession,
    profile: ProfileDep,
    request_id: RequestId,
    answer_id: str,
    body: AnswerCreate,
):
    a = db.get(AnswerBankEntry, answer_id)
    if not a or a.profile_id != profile.id:
        raise ApiError("ANSWER_NOT_FOUND", "Not found", http_status=404)
    a.question_text = body.question_text
    a.answer_text = body.answer_text
    if body.answer_format:
        a.answer_format = body.answer_format[:64]
    if body.source:
        a.source = body.source[:64]
    a.confidence = body.confidence
    a.updated_at = _utcnow()
    return success_envelope(
        {
            "id": a.id,
            "question_key": a.question_key,
            "question_text": a.question_text,
            "answer_text": a.answer_text,
            "answer_format": a.answer_format,
            "source": a.source,
            "confidence": a.confidence,
            "status": a.status,
            "updated_at": a.updated_at.isoformat().replace("+00:00", "Z"),
        },
        request_id,
    )


@router.delete("/answer-bank/{answer_id}")
def delete_answer(
    request: Request,
    db: DbSession,
    profile: ProfileDep,
    request_id: RequestId,
    answer_id: str,
):
    a = db.get(AnswerBankEntry, answer_id)
    if not a or a.profile_id != profile.id:
        raise ApiError("ANSWER_NOT_FOUND", "Not found", http_status=404)
    a.status = "archived"
    a.updated_at = _utcnow()
    return success_envelope({"deleted": True}, request_id)


# --- discovery & jobs ---


class DiscoveryPostBody(BaseModel):
    model_config = {"extra": "ignore"}

    intent: dict[str, Any] | None = None
    sources: list[str] | None = None
    max_jobs: int | None = None
    dry_run: bool = False


async def _discovery_bg(
    run_id: str,
    profile_id: str,
    sources: list[str] | None,
    max_jobs: int | None,
    dry_run: bool,
) -> None:
    factory = get_session_factory()
    db = factory()
    try:
        dr = db.get(DiscoveryRun, run_id)
        intent_snapshot = dr.intent_snapshot_json if dr else None
        await execute_discovery_pipeline(
            db,
            run_id=run_id,
            profile_id=profile_id,
            dry_run=dry_run,
            intent_snapshot_json=intent_snapshot,
            sources=sources,
            max_jobs=max_jobs,
        )
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("discovery pipeline failed")
    finally:
        db.close()


@router.post("/discovery-runs", status_code=202)
async def post_discovery(
    request: Request,
    db: DbSession,
    profile: ProfileDep,
    request_id: RequestId,
    background_tasks: BackgroundTasks,
    body: DiscoveryPostBody = Body(),
):
    check_discovery_cooldown()
    intent_snapshot: dict[str, Any] | None = None
    resolution_strategy: str | None = None
    if body.intent is not None:
        try:
            parsed_intent = parse_intent_dict(body.intent)
            intent_snapshot = redact_intent_for_snapshot(parsed_intent)
            resolution_strategy = parsed_intent.resolution_strategy
        except ValidationError as e:
            raise ApiError(
                "DISCOVERY_INTENT_INVALID",
                "Invalid discovery intent.",
                http_status=422,
                details={"errors": e.errors()},
            ) from e
    dr = DiscoveryRun(
        id=new_id("disc_run"),
        profile_id=profile.id,
        status="queued",
        phase="init",
        sub_phase=None,
        resolution_strategy=resolution_strategy,
        intent_snapshot_json=intent_snapshot,
        source_count=0,
        companies_targeted=0,
        companies_resolved=0,
        boards_resolved=0,
        companies_failed=0,
        robots_denied_count=0,
        jobs_seen=0,
        jobs_created=0,
        jobs_updated=0,
        error_code=None,
        started_at=None,
        finished_at=None,
        created_at=_utcnow(),
        updated_at=_utcnow(),
    )
    db.add(dr)
    db.commit()
    background_tasks.add_task(
        _discovery_bg,
        dr.id,
        profile.id,
        body.sources,
        body.max_jobs,
        body.dry_run,
    )
    return success_envelope({"discovery_run_id": dr.id, "status": "queued"}, request_id)


def _discovery_dict(dr: DiscoveryRun) -> dict[str, Any]:
    return {
        "id": dr.id,
        "status": dr.status,
        "phase": dr.phase,
        "sub_phase": dr.sub_phase,
        "resolution_strategy": dr.resolution_strategy,
        "intent_summary": dr.intent_snapshot_json,
        "source_count": dr.source_count,
        "companies_targeted": dr.companies_targeted,
        "companies_resolved": dr.companies_resolved,
        "boards_resolved": dr.boards_resolved,
        "companies_failed": dr.companies_failed,
        "robots_denied_count": dr.robots_denied_count,
        "jobs_seen": dr.jobs_seen,
        "jobs_created": dr.jobs_created,
        "jobs_updated": dr.jobs_updated,
        "error_code": dr.error_code,
        "started_at": dr.started_at.isoformat().replace("+00:00", "Z") if dr.started_at else None,
        "finished_at": dr.finished_at.isoformat().replace("+00:00", "Z") if dr.finished_at else None,
        "updated_at": dr.updated_at.isoformat().replace("+00:00", "Z"),
    }


@router.get("/discovery-runs/{discovery_run_id}")
def get_discovery_run(
    request: Request,
    db: DbSession,
    profile: ProfileDep,
    request_id: RequestId,
    discovery_run_id: str,
):
    dr = db.get(DiscoveryRun, discovery_run_id)
    if not dr or dr.profile_id != profile.id:
        raise ApiError("DISCOVERY_RUN_NOT_FOUND", "Not found", http_status=404)
    return success_envelope(_discovery_dict(dr), request_id)


def _latest_rankings(db: Session, profile_id: str) -> dict[str, JobRanking]:
    subq = (
        select(JobRanking.job_id, func.max(JobRanking.ranked_at).label("mx"))
        .where(JobRanking.profile_id == profile_id)
        .group_by(JobRanking.job_id)
    ).subquery()
    rows = db.execute(
        select(JobRanking).join(
            subq,
            (JobRanking.job_id == subq.c.job_id) & (JobRanking.ranked_at == subq.c.mx),
        ).where(JobRanking.profile_id == profile_id)
    ).scalars().all()
    return {r.job_id: r for r in rows}


@router.get("/jobs")
def list_jobs(
    request: Request,
    db: DbSession,
    profile: ProfileDep,
    request_id: RequestId,
    status: str | None = None,
    q: str | None = None,
    location: str | None = None,
    remote: bool | None = None,
    min_score: float | None = None,
    source: str | None = None,
    posted_after: datetime | None = None,
    limit: int = Query(50, ge=1, le=200),
    cursor: str | None = None,
    sort: str = Query("score_desc"),
):
    if sort not in ("score_desc", "posted_desc"):
        raise ApiError("VALIDATION_INVALID_QUERY", "Invalid sort", http_status=400)
    rank_map = _latest_rankings(db, profile.id)
    jq = select(Job)
    if status:
        jq = jq.where(Job.status == status)
    if source:
        jq = jq.where(Job.source == source)
    if q:
        jq = jq.where(or_(Job.title.ilike(f"%{q}%"), Job.company_name.ilike(f"%{q}%")))
    if location:
        jq = jq.where(Job.location_text.ilike(f"%{location}%"))
    if remote is not None:
        jq = jq.where(Job.is_remote == remote)
    if posted_after:
        jq = jq.where(Job.posted_at > posted_after)
    jobs = db.execute(jq).scalars().all()
    scored: list[tuple[Job, JobRanking | None]] = []
    for j in jobs:
        rk = rank_map.get(j.id)
        if min_score is not None and (rk is None or rk.score_total < min_score):
            continue
        scored.append((j, rk))
    if sort == "score_desc":
        scored.sort(key=lambda t: (-(t[1].score_total if t[1] else 0), t[0].title))
    else:
        scored.sort(
            key=lambda t: (
                -(t[0].posted_at.timestamp() if t[0].posted_at else 0),
                t[0].title,
            )
        )
    off = decode_cursor(cursor)
    page = scored[off : off + limit]
    ranked = []
    for idx, (j, rk) in enumerate(page, start=off + 1):
        ranking = None
        if rk:
            ranking = {
                "score": rk.score_total,
                "rank": idx,
                "signals": {
                    "title": rk.score_title,
                    "semantic": rk.score_semantic,
                    "location": rk.score_location,
                    "recency": rk.score_recency,
                    "penalty": rk.score_penalty,
                },
                "explanation_ref": None,
            }
        ranked.append(
            {
                "id": j.id,
                "title": j.title,
                "company_name": j.company_name,
                "location_text": j.location_text,
                "is_remote": j.is_remote,
                "canonical_url": j.canonical_url,
                "status": j.status,
                "ranking": ranking,
                "posted_at": j.posted_at.isoformat().replace("+00:00", "Z") if j.posted_at else None,
                "discovered_at": j.discovered_at.isoformat().replace("+00:00", "Z"),
            }
        )
    next_off = off + limit
    has_more = next_off < len(scored)
    return success_envelope(
        {
            "items": ranked,
            "next_cursor": encode_cursor(next_off) if has_more else None,
            "has_more": has_more,
        },
        request_id,
    )


class QueueJobBody(BaseModel):
    resume_version_id: str | None = None
    cover_letter_id: str | None = None


@router.post("/jobs/{job_id}/queue")
def queue_job(
    request: Request,
    db: DbSession,
    profile: ProfileDep,
    request_id: RequestId,
    job_id: str,
    body: QueueJobBody = Body(),
):
    job = db.get(Job, job_id)
    if not job:
        raise ApiError("JOB_NOT_FOUND", "Job not found", http_status=404)
    rv_id = body.resume_version_id
    if rv_id:
        rv = db.get(ResumeVersion, rv_id)
        if not rv:
            raise ApiError("RESUME_VERSION_NOT_FOUND", "Version not found", http_status=404)
        resume = db.get(Resume, rv.resume_id)
        if not resume or resume.profile_id != profile.id:
            raise ApiError("RESUME_VERSION_NOT_FOUND", "Version not found", http_status=404)
    existing = db.execute(
        select(Application).where(Application.job_id == job_id, Application.profile_id == profile.id)
    ).scalars().first()
    if existing:
        raise ApiError("APPLICATION_ALREADY_EXISTS", "Already queued", http_status=409)
    app = Application(
        id=new_id("app"),
        job_id=job_id,
        profile_id=profile.id,
        selected_resume_version_id=rv_id,
        status="queued",
        queued_at=_utcnow(),
        submitted_at=None,
        last_run_id=None,
        submission_artifact_ref=None,
        created_at=_utcnow(),
        updated_at=_utcnow(),
    )
    db.add(app)
    job.status = "queued"
    return success_envelope({"application_id": app.id, "status": app.status}, request_id)


# --- applications ---


def _application_dict(db: Session, a: Application) -> dict[str, Any]:
    last_run = None
    if a.last_run_id:
        last_run = db.get(ApplicationRun, a.last_run_id)
    return {
        "id": a.id,
        "job_id": a.job_id,
        "profile_id": a.profile_id,
        "selected_resume_version_id": a.selected_resume_version_id,
        "status": a.status,
        "queued_at": a.queued_at.isoformat().replace("+00:00", "Z"),
        "submitted_at": a.submitted_at.isoformat().replace("+00:00", "Z") if a.submitted_at else None,
        "last_run_id": a.last_run_id,
        "submission_artifact_ref": a.submission_artifact_ref,
        "updated_at": a.updated_at.isoformat().replace("+00:00", "Z"),
        "latest_run": (
            {
                "id": last_run.id,
                "status": last_run.status,
                "updated_at": last_run.updated_at.isoformat().replace("+00:00", "Z"),
            }
            if last_run
            else None
        ),
    }


@router.get("/applications")
def list_applications(
    request: Request,
    db: DbSession,
    profile: ProfileDep,
    request_id: RequestId,
    status: str | None = None,
    job_id: str | None = None,
    limit: int = Query(50, ge=1, le=200),
    cursor: str | None = None,
    sort: str = "queued_desc",
):
    q = select(Application).where(Application.profile_id == profile.id)
    if status:
        q = q.where(Application.status == status)
    if job_id:
        q = q.where(Application.job_id == job_id)
    rows = db.execute(q).scalars().all()
    rows.sort(key=lambda a: a.queued_at.timestamp(), reverse=True)
    off = decode_cursor(cursor)
    page = rows[off : off + limit]
    items = [_application_dict(db, a) for a in page]
    next_off = off + limit
    has_more = next_off < len(rows)
    return success_envelope(
        {"items": items, "next_cursor": encode_cursor(next_off) if has_more else None, "has_more": has_more},
        request_id,
    )


@router.get("/applications/{application_id}")
def get_application(
    request: Request,
    db: DbSession,
    profile: ProfileDep,
    request_id: RequestId,
    application_id: str,
):
    a = db.get(Application, application_id)
    if not a or a.profile_id != profile.id:
        raise ApiError("APPLICATION_NOT_FOUND", "Not found", http_status=404)
    return success_envelope(_application_dict(db, a), request_id)


# --- application runs ---


class StartRunBody(BaseModel):
    application_id: str | None = None
    job_id: str | None = None
    resume_version_id: str


def _append_event(
    db: Session,
    *,
    run_id: str,
    name: str,
    payload: dict[str, Any],
    application_id: str | None,
    job_id: str | None,
    severity: str = "info",
) -> None:
    ev = RunEvent(
        id=new_id("evt"),
        schema_version=1,
        event_name=name,
        occurred_at=_utcnow(),
        run_id=run_id,
        step_id=None,
        severity=severity,
        producer="api.control_plane",
        payload=payload,
        error_code=None,
        artifact_ids=None,
        application_id=application_id,
        job_id=job_id,
        correlation_id=None,
        created_at=_utcnow(),
    )
    db.add(ev)


@router.post("/application-runs/start", status_code=202)
def start_run(
    request: Request,
    db: DbSession,
    profile: ProfileDep,
    request_id: RequestId,
    body: StartRunBody,
):
    if not body.resume_version_id:
        raise ApiError(
            "VALIDATION_REQUIRED_FIELD_MISSING",
            "resume_version_id required",
            http_status=422,
            details={
                "field_errors": [
                    {
                        "field_path": "resume_version_id",
                        "code": "required",
                        "message": "resume_version_id is required",
                        "constraint": "non_empty",
                    }
                ],
                "invalid_fields": ["resume_version_id"],
            },
        )
    rv = db.get(ResumeVersion, body.resume_version_id)
    if not rv:
        raise ApiError("RESUME_VERSION_NOT_FOUND", "Not found", http_status=404)
    resume = db.get(Resume, rv.resume_id)
    if not resume or resume.profile_id != profile.id:
        raise ApiError("RESUME_VERSION_NOT_FOUND", "Not found", http_status=404)
    app: Application | None = None
    if body.application_id:
        app = db.get(Application, body.application_id)
        if not app or app.profile_id != profile.id:
            raise ApiError("RUN_INVALID_START_STATE", "Invalid application", http_status=409)
        if app.status not in ("queued",):
            raise ApiError("RUN_INVALID_START_STATE", "Application not startable", http_status=409)
    elif body.job_id:
        app = db.execute(
            select(Application).where(Application.job_id == body.job_id, Application.profile_id == profile.id)
        ).scalars().first()
        if not app:
            raise ApiError("RUN_INVALID_START_STATE", "No application for job", http_status=409)
        if app.status not in ("queued",):
            raise ApiError("RUN_INVALID_START_STATE", "Application not startable", http_status=409)
    else:
        raise ApiError(
            "VALIDATION_REQUIRED_FIELD_MISSING",
            "application_id or job_id required",
            http_status=422,
        )

    run = ApplicationRun(
        id=new_id("run"),
        application_id=app.id,
        job_id=app.job_id,
        profile_id=profile.id,
        resume_version_id=rv.id,
        status="queued",
        pause_reason=None,
        failure_code=None,
        current_step_id=None,
        profile_snapshot_ref=f"snap_{new_id('snap')}",
        portal_session_id=None,
        submission_artifact_id=None,
        started_at=None,
        ended_at=None,
        last_checkpoint_at=None,
        created_at=_utcnow(),
        updated_at=_utcnow(),
    )
    db.add(run)
    db.flush()
    app.last_run_id = run.id
    app.status = "in_progress"
    app.updated_at = _utcnow()
    _append_event(
        db,
        run_id=run.id,
        name="run_created",
        payload={"status": "queued"},
        application_id=app.id,
        job_id=app.job_id,
    )
    return success_envelope({"run_id": run.id, "application_id": app.id, "status": run.status}, request_id)


class NoteBody(BaseModel):
    reason_note: str | None = None
    manual_resolution_note: str | None = None


@router.post("/application-runs/{run_id}/pause")
def pause_run(
    request: Request,
    db: DbSession,
    profile: ProfileDep,
    request_id: RequestId,
    run_id: str,
    body: NoteBody = Body(),
):
    run = db.get(ApplicationRun, run_id)
    if not run or run.profile_id != profile.id:
        raise ApiError("RUN_NOT_FOUND", "Not found", http_status=404)
    if run.status not in ("running", "queued"):
        raise ApiError("RUN_TRANSITION_FORBIDDEN", "Cannot pause from this state", http_status=409)
    run.status = "paused"
    run.pause_reason = body.reason_note or "user_requested"
    run.updated_at = _utcnow()
    _append_event(
        db,
        run_id=run.id,
        name="state_transitioned",
        payload={"to": "paused"},
        application_id=run.application_id,
        job_id=run.job_id,
    )
    return success_envelope({"run_id": run.id, "status": run.status}, request_id)


@router.post("/application-runs/{run_id}/resume", status_code=202)
def resume_run(
    request: Request,
    db: DbSession,
    profile: ProfileDep,
    request_id: RequestId,
    run_id: str,
    body: NoteBody = Body(),
):
    run = db.get(ApplicationRun, run_id)
    if not run or run.profile_id != profile.id:
        raise ApiError("RUN_NOT_FOUND", "Not found", http_status=404)
    if run.status != "paused":
        raise ApiError("RUN_TRANSITION_FORBIDDEN", "Not paused", http_status=409)
    open_tasks = db.execute(
        select(ManualTask).where(
            ManualTask.run_id == run_id,
            ManualTask.status.in_(("open", "in_progress")),
        )
    ).scalars().all()
    if open_tasks:
        raise ApiError("MANUAL_TASKS_UNRESOLVED", "Resolve manual tasks first", http_status=409)
    run.status = "queued"
    run.pause_reason = None
    run.updated_at = _utcnow()
    _append_event(
        db,
        run_id=run.id,
        name="state_transitioned",
        payload={"to": "queued", "note": body.manual_resolution_note},
        application_id=run.application_id,
        job_id=run.job_id,
    )
    return success_envelope({"run_id": run.id, "status": run.status}, request_id)


@router.post("/application-runs/{run_id}/cancel")
def cancel_run(
    request: Request,
    db: DbSession,
    profile: ProfileDep,
    request_id: RequestId,
    run_id: str,
):
    run = db.get(ApplicationRun, run_id)
    if not run or run.profile_id != profile.id:
        raise ApiError("RUN_NOT_FOUND", "Not found", http_status=404)
    if run.status in ("submitted", "failed", "cancelled"):
        raise ApiError("RUN_TRANSITION_FORBIDDEN", "Already terminal", http_status=409)
    run.status = "cancelled"
    run.ended_at = _utcnow()
    run.updated_at = _utcnow()
    app = db.get(Application, run.application_id)
    if app:
        app.status = "cancelled"
        app.updated_at = _utcnow()
    _append_event(
        db,
        run_id=run.id,
        name="state_transitioned",
        payload={"to": "cancelled"},
        application_id=run.application_id,
        job_id=run.job_id,
    )
    return success_envelope({"run_id": run.id, "status": run.status}, request_id)


def _run_dict(run: ApplicationRun) -> dict[str, Any]:
    return {
        "id": run.id,
        "application_id": run.application_id,
        "job_id": run.job_id,
        "profile_id": run.profile_id,
        "resume_version_id": run.resume_version_id,
        "status": run.status,
        "pause_reason": run.pause_reason,
        "failure_code": run.failure_code,
        "current_step_id": run.current_step_id,
        "profile_snapshot_ref": run.profile_snapshot_ref,
        "last_checkpoint_at": run.last_checkpoint_at.isoformat().replace("+00:00", "Z")
        if run.last_checkpoint_at
        else None,
        "portal_session_id": run.portal_session_id,
        "submission_artifact_id": run.submission_artifact_id,
        "started_at": run.started_at.isoformat().replace("+00:00", "Z") if run.started_at else None,
        "ended_at": run.ended_at.isoformat().replace("+00:00", "Z") if run.ended_at else None,
        "updated_at": run.updated_at.isoformat().replace("+00:00", "Z"),
    }


@router.get("/application-runs/{run_id}")
def get_run(
    request: Request,
    db: DbSession,
    profile: ProfileDep,
    request_id: RequestId,
    run_id: str,
):
    run = db.get(ApplicationRun, run_id)
    if not run or run.profile_id != profile.id:
        raise ApiError("RUN_NOT_FOUND", "Not found", http_status=404)
    return success_envelope(_run_dict(run), request_id)


@router.get("/application-runs")
def list_runs(
    request: Request,
    db: DbSession,
    profile: ProfileDep,
    request_id: RequestId,
    status: str | None = None,
    job_id: str | None = None,
    application_id: str | None = None,
    limit: int = Query(50, ge=1, le=200),
    cursor: str | None = None,
    sort: str = "updated_desc",
):
    q = select(ApplicationRun).where(ApplicationRun.profile_id == profile.id)
    if status:
        q = q.where(ApplicationRun.status == status)
    if job_id:
        q = q.where(ApplicationRun.job_id == job_id)
    if application_id:
        q = q.where(ApplicationRun.application_id == application_id)
    rows = db.execute(q).scalars().all()
    rows.sort(key=lambda r: r.updated_at.timestamp(), reverse=True)
    off = decode_cursor(cursor)
    page = rows[off : off + limit]
    items = [_run_dict(r) for r in page]
    next_off = off + limit
    has_more = next_off < len(rows)
    return success_envelope(
        {"items": items, "next_cursor": encode_cursor(next_off) if has_more else None, "has_more": has_more},
        request_id,
    )


# --- manual tasks ---


def _task_dict(t: ManualTask) -> dict[str, Any]:
    return {
        "id": t.id,
        "run_id": t.run_id,
        "application_id": t.application_id,
        "task_type": t.task_type,
        "reason_code": t.reason_code,
        "status": t.status,
        "instructions": t.instructions,
        "context_ref": None,
        "created_at": t.created_at.isoformat().replace("+00:00", "Z"),
        "resolved_at": t.resolved_at.isoformat().replace("+00:00", "Z") if t.resolved_at else None,
        "updated_at": t.updated_at.isoformat().replace("+00:00", "Z"),
    }


@router.get("/manual-tasks")
def list_manual_tasks(
    request: Request,
    db: DbSession,
    profile: ProfileDep,
    request_id: RequestId,
    status: str | None = None,
    run_id: str | None = None,
    application_id: str | None = None,
    task_type: str | None = None,
    limit: int = Query(50, ge=1, le=200),
    cursor: str | None = None,
):
    q = select(ManualTask).join(ApplicationRun, ManualTask.run_id == ApplicationRun.id).where(
        ApplicationRun.profile_id == profile.id
    )
    if status:
        q = q.where(ManualTask.status == status)
    if run_id:
        q = q.where(ManualTask.run_id == run_id)
    if application_id:
        q = q.where(ManualTask.application_id == application_id)
    if task_type:
        q = q.where(ManualTask.task_type == task_type)
    rows = db.execute(q).scalars().all()
    off = decode_cursor(cursor)
    page = rows[off : off + limit]
    items = [_task_dict(t) for t in page]
    next_off = off + limit
    has_more = next_off < len(rows)
    return success_envelope(
        {"items": items, "next_cursor": encode_cursor(next_off) if has_more else None, "has_more": has_more},
        request_id,
    )


@router.get("/manual-tasks/{task_id}")
def get_manual_task(
    request: Request,
    db: DbSession,
    profile: ProfileDep,
    request_id: RequestId,
    task_id: str,
):
    t = db.get(ManualTask, task_id)
    if not t:
        raise ApiError("MANUAL_TASK_NOT_FOUND", "Not found", http_status=404)
    run = db.get(ApplicationRun, t.run_id)
    if not run or run.profile_id != profile.id:
        raise ApiError("MANUAL_TASK_NOT_FOUND", "Not found", http_status=404)
    return success_envelope(_task_dict(t), request_id)


class ResolveTaskBody(BaseModel):
    resolution_type: str
    resolved_values: dict[str, Any] | None = None
    note: str | None = None


@router.post("/manual-tasks/{task_id}/resolve")
def resolve_task(
    request: Request,
    db: DbSession,
    profile: ProfileDep,
    request_id: RequestId,
    task_id: str,
    body: ResolveTaskBody,
):
    if not body.resolution_type:
        raise ApiError("VALIDATION_REQUIRED_FIELD_MISSING", "resolution_type required", http_status=422)
    t = db.get(ManualTask, task_id)
    if not t:
        raise ApiError("MANUAL_TASK_NOT_FOUND", "Not found", http_status=404)
    run = db.get(ApplicationRun, t.run_id)
    if not run or run.profile_id != profile.id:
        raise ApiError("MANUAL_TASK_NOT_FOUND", "Not found", http_status=404)
    if t.status in ("resolved", "cancelled"):
        raise ApiError("VALIDATION_CONFLICT", "Already resolved", http_status=409)
    t.status = "resolved"
    t.resolved_at = _utcnow()
    t.updated_at = _utcnow()
    return success_envelope({"manual_task": _task_dict(t), "run_id": t.run_id}, request_id)


# --- events & artifacts ---


def _run_event_projection(ev: RunEvent) -> dict[str, Any]:
    return {
        "schema_version": ev.schema_version,
        "event_id": ev.id,
        "event_name": ev.event_name,
        "occurred_at": ev.occurred_at.isoformat().replace("+00:00", "Z"),
        "run_id": ev.run_id,
        "step_id": ev.step_id,
        "severity": ev.severity,
        "producer": ev.producer,
        "error_code": ev.error_code,
        "artifact_ids": ev.artifact_ids,
        "application_id": ev.application_id,
        "job_id": ev.job_id,
        "payload": ev.payload,
    }


@router.get("/application-runs/{run_id}/events")
def replay_events(
    request: Request,
    db: DbSession,
    profile: ProfileDep,
    request_id: RequestId,
    run_id: str,
    cursor: str | None = None,
    limit: int = Query(50, ge=1, le=500),
    since: datetime | None = None,
    severity: str | None = None,
):
    run = db.get(ApplicationRun, run_id)
    if not run or run.profile_id != profile.id:
        raise ApiError("RUN_NOT_FOUND", "Not found", http_status=404)
    q = select(RunEvent).where(RunEvent.run_id == run_id)
    if since:
        q = q.where(RunEvent.occurred_at > since)
    if severity:
        q = q.where(RunEvent.severity == severity)
    q = q.order_by(RunEvent.occurred_at.asc())
    rows = db.execute(q).scalars().all()
    off = decode_cursor(cursor)
    page = rows[off : off + limit]
    items = []
    for ev in page:
        items.append(_run_event_projection(ev))
    next_off = off + limit
    has_more = next_off < len(rows)
    return success_envelope(
        {"items": items, "next_cursor": encode_cursor(next_off) if has_more else None, "has_more": has_more},
        request_id,
    )


@router.get("/application-runs/{run_id}/events/stream")
def stream_events(
    request: Request,
    profile: ProfileDep,
    run_id: str,
):
    """SSE replay plus polling so live execution events appear while the runtime worker appends rows."""
    factory = get_session_factory()
    db = factory()
    try:
        run = db.get(ApplicationRun, run_id)
        if not run or run.profile_id != profile.id:
            raise ApiError("RUN_NOT_FOUND", "Not found", http_status=404)
    finally:
        db.close()

    def gen():
        yield "retry: 3000\n\n"
        factory2 = get_session_factory()
        db2 = factory2()
        sent: set[str] = set()
        try:
            rows = (
                db2.execute(
                    select(RunEvent).where(RunEvent.run_id == run_id).order_by(RunEvent.occurred_at.asc())
                )
                .scalars()
                .all()
            )
            for ev in rows:
                sent.add(ev.id)
                line = json.dumps(_run_event_projection(ev), default=str)
                yield f"id: {ev.id}\nevent: run_event\ndata: {line}\n\n"
            idle_polls = 0
            while True:
                time.sleep(0.4)
                run2 = db2.get(ApplicationRun, run_id)
                rows2 = (
                    db2.execute(
                        select(RunEvent).where(RunEvent.run_id == run_id).order_by(RunEvent.occurred_at.asc())
                    )
                    .scalars()
                    .all()
                )
                new_any = False
                for ev in rows2:
                    if ev.id in sent:
                        continue
                    sent.add(ev.id)
                    new_any = True
                    line = json.dumps(_run_event_projection(ev), default=str)
                    yield f"id: {ev.id}\nevent: run_event\ndata: {line}\n\n"
                if new_any:
                    idle_polls = 0
                else:
                    idle_polls += 1
                if run2 and run2.status in ("submitted", "failed", "cancelled") and idle_polls >= 25:
                    break
        finally:
            db2.close()
        yield ": heartbeat\n\n"

    return StreamingResponse(gen(), media_type="text/event-stream")


@router.get("/artifacts/{artifact_id}")
def get_artifact_meta(
    request: Request,
    settings: SettingsDep,
    request_id: RequestId,
    db: DbSession,
    artifact_id: str,
):
    art = db.get(Artifact, artifact_id)
    if not art:
        raise ApiError("ARTIFACT_NOT_FOUND", "Not found", http_status=404)
    url = f"{settings.public_base_url.rstrip('/')}/api/artifacts/{artifact_id}/download"
    return success_envelope(
        {
            "artifact_id": art.id,
            "content_type": art.content_type,
            "size_bytes": art.size_bytes,
            "download_url": url,
        },
        request_id,
    )


@router.get("/artifacts/{artifact_id}/download")
def download_artifact(
    request: Request,
    db: DbSession,
    artifact_id: str,
):
    art = db.get(Artifact, artifact_id)
    if not art:
        raise ApiError("ARTIFACT_NOT_FOUND", "Not found", http_status=404)
    path = artifact_absolute_path(art)
    if not path.is_file():
        raise ApiError("ARTIFACT_NOT_FOUND", "Missing data", http_status=404)
    return FileResponse(path=path, filename=path.name, media_type=art.content_type)
