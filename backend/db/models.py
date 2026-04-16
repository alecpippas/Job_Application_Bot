from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from backend.db.base import Base
# Base is just a wrapper class around the SQLAlchemy Base class, DeclarativeBase; it is used to define the database models (i.e. tables in the database)


class Profile(Base):
    __tablename__ = "profiles"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    full_name: Mapped[str] = mapped_column(String(512))
    email: Mapped[str] = mapped_column(String(512), unique=True)
    phone: Mapped[str] = mapped_column(String(64))
    location_city: Mapped[str] = mapped_column(String(256))
    location_region: Mapped[str] = mapped_column(String(256), default="")
    location_country: Mapped[str] = mapped_column(String(128))
    linkedin_url: Mapped[str] = mapped_column(String(1024), default="")
    portfolio_url: Mapped[str] = mapped_column(String(1024), default="")
    work_authorization: Mapped[str] = mapped_column(String(128))
    requires_sponsorship: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class JobPreferences(Base):
    __tablename__ = "job_preferences"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    profile_id: Mapped[str] = mapped_column(String(64), ForeignKey("profiles.id"), unique=True)
    preferred_titles_json: Mapped[list[Any]] = mapped_column(JSON, default=list)
    preferred_locations_json: Mapped[list[Any]] = mapped_column(JSON, default=list)
    remote_preference: Mapped[str] = mapped_column(String(64), default="any")
    employment_types_json: Mapped[list[Any]] = mapped_column(JSON, default=list)
    salary_min: Mapped[float | None] = mapped_column(Float, nullable=True)
    salary_currency: Mapped[str] = mapped_column(String(8), default="USD")
    exclude_keywords_json: Mapped[list[Any]] = mapped_column(JSON, default=list)
    include_keywords_json: Mapped[list[Any]] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class PortalAccountsMeta(Base):
    __tablename__ = "portal_accounts_meta"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    profile_id: Mapped[str] = mapped_column(String(64), ForeignKey("profiles.id"))
    portal_key: Mapped[str] = mapped_column(String(128))
    account_label: Mapped[str] = mapped_column(String(256))
    login_identifier_hint: Mapped[str] = mapped_column(String(512), default="")
    last_validated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    session_status: Mapped[str] = mapped_column(String(32), default="unknown")
    session_artifact_ref: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    __table_args__ = (UniqueConstraint("profile_id", "portal_key", "account_label", name="uq_portal_meta"),)


class Artifact(Base):
    __tablename__ = "artifacts"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    content_type: Mapped[str] = mapped_column(String(256))
    size_bytes: Mapped[int] = mapped_column(Integer)
    storage_key: Mapped[str] = mapped_column(String(1024))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Resume(Base):
    __tablename__ = "resumes"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    profile_id: Mapped[str] = mapped_column(String(64), ForeignKey("profiles.id"))
    name: Mapped[str] = mapped_column(String(512))
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(32), default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class ResumeVersion(Base):
    __tablename__ = "resume_versions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    resume_id: Mapped[str] = mapped_column(String(64), ForeignKey("resumes.id"))
    version_number: Mapped[int] = mapped_column(Integer)
    artifact_id: Mapped[str] = mapped_column(String(64), ForeignKey("artifacts.id"))
    artifact_path: Mapped[str] = mapped_column(String(2048))
    file_name: Mapped[str] = mapped_column(String(512))
    mime_type: Mapped[str] = mapped_column(String(256))
    file_size_bytes: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64))
    parsed_text_ref: Mapped[str | None] = mapped_column(String(512), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    __table_args__ = (UniqueConstraint("resume_id", "version_number", name="uq_resume_version"),)


class CoverLetter(Base):
    __tablename__ = "cover_letters"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    profile_id: Mapped[str] = mapped_column(String(64), ForeignKey("profiles.id"))
    title: Mapped[str] = mapped_column(String(512))
    body_markdown: Mapped[str] = mapped_column(Text)
    target_role_hint: Mapped[str] = mapped_column(String(512), default="")
    target_company_hint: Mapped[str] = mapped_column(String(512), default="")
    status: Mapped[str] = mapped_column(String(32), default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class AnswerBankEntry(Base):
    __tablename__ = "answer_bank"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    profile_id: Mapped[str] = mapped_column(String(64), ForeignKey("profiles.id"))
    question_key: Mapped[str] = mapped_column(String(512))
    question_text: Mapped[str] = mapped_column(Text)
    answer_text: Mapped[str] = mapped_column(Text)
    answer_format: Mapped[str] = mapped_column(String(64), default="plain")
    source: Mapped[str] = mapped_column(String(64), default="user")
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    __table_args__ = (UniqueConstraint("profile_id", "question_key", name="uq_answer_key"),)


class JobSource(Base):
    __tablename__ = "job_sources"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    source: Mapped[str] = mapped_column(String(64))
    source_org_id: Mapped[str] = mapped_column(String(256))
    source_org_name: Mapped[str] = mapped_column(String(512))
    source_base_url: Mapped[str] = mapped_column(String(2048))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    __table_args__ = (UniqueConstraint("source", "source_org_id", name="uq_job_source"),)


class Job(Base):
    __tablename__ = "jobs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    job_source_id: Mapped[str] = mapped_column(String(64), ForeignKey("job_sources.id"))
    canonical_url: Mapped[str] = mapped_column(String(4096))
    title: Mapped[str] = mapped_column(String(1024))
    company_name: Mapped[str] = mapped_column(String(512))
    location_text: Mapped[str] = mapped_column(String(1024), default="")
    is_remote: Mapped[bool] = mapped_column(Boolean, default=False)
    employment_type: Mapped[str] = mapped_column(String(64), default="full_time")
    description_text: Mapped[str] = mapped_column(Text, default="")
    posted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    discovered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    source: Mapped[str] = mapped_column(String(64))
    source_id: Mapped[str] = mapped_column(String(512))
    raw_payload_artifact_ref: Mapped[str | None] = mapped_column(String(128), nullable=True)
    fingerprint: Mapped[str] = mapped_column(String(128), unique=True)
    status: Mapped[str] = mapped_column(String(32), default="discovered")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    __table_args__ = (UniqueConstraint("source", "source_id", name="uq_job_source_id"),)


class JobRanking(Base):
    __tablename__ = "job_rankings"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    job_id: Mapped[str] = mapped_column(String(64), ForeignKey("jobs.id"))
    profile_id: Mapped[str] = mapped_column(String(64), ForeignKey("profiles.id"))
    score_total: Mapped[float] = mapped_column(Float)
    score_title: Mapped[float] = mapped_column(Float, default=0.0)
    score_semantic: Mapped[float] = mapped_column(Float, default=0.0)
    score_location: Mapped[float] = mapped_column(Float, default=0.0)
    score_recency: Mapped[float] = mapped_column(Float, default=0.0)
    score_penalty: Mapped[float] = mapped_column(Float, default=0.0)
    reason_summary: Mapped[str] = mapped_column(String(2048), default="")
    ranked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    __table_args__ = (UniqueConstraint("job_id", "profile_id", "ranked_at", name="uq_ranking_run"),)


class DiscoveryRun(Base):
    __tablename__ = "discovery_runs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    profile_id: Mapped[str] = mapped_column(String(64), ForeignKey("profiles.id"))
    status: Mapped[str] = mapped_column(String(32), default="queued")
    phase: Mapped[str] = mapped_column(String(64), default="init")
    sub_phase: Mapped[str | None] = mapped_column(String(64), nullable=True)
    resolution_strategy: Mapped[str | None] = mapped_column(String(32), nullable=True)
    intent_snapshot_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    source_count: Mapped[int] = mapped_column(Integer, default=0)
    companies_targeted: Mapped[int] = mapped_column(Integer, default=0)
    companies_resolved: Mapped[int] = mapped_column(Integer, default=0)
    boards_resolved: Mapped[int] = mapped_column(Integer, default=0)
    companies_failed: Mapped[int] = mapped_column(Integer, default=0)
    robots_denied_count: Mapped[int] = mapped_column(Integer, default=0)
    jobs_seen: Mapped[int] = mapped_column(Integer, default=0)
    jobs_created: Mapped[int] = mapped_column(Integer, default=0)
    jobs_updated: Mapped[int] = mapped_column(Integer, default=0)
    error_code: Mapped[str | None] = mapped_column(String(128), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class DiscoveryTarget(Base):
    __tablename__ = "discovery_targets"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    discovery_run_id: Mapped[str] = mapped_column(String(64), ForeignKey("discovery_runs.id", ondelete="CASCADE"))
    company_name: Mapped[str] = mapped_column(String(512))
    status: Mapped[str] = mapped_column(String(32), default="pending")
    domain_guess: Mapped[str | None] = mapped_column(String(256), nullable=True)
    careers_url_resolved: Mapped[str | None] = mapped_column(String(4096), nullable=True)
    priority: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class ResolvedBoard(Base):
    __tablename__ = "resolved_boards"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    discovery_run_id: Mapped[str] = mapped_column(String(64), ForeignKey("discovery_runs.id", ondelete="CASCADE"))
    discovery_target_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("discovery_targets.id", ondelete="SET NULL"), nullable=True
    )
    vendor: Mapped[str] = mapped_column(String(64))
    connector_params_json: Mapped[dict[str, Any]] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(32), default="resolved")
    careers_url: Mapped[str | None] = mapped_column(String(4096), nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(4096), nullable=True)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Application(Base):
    __tablename__ = "applications"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    job_id: Mapped[str] = mapped_column(String(64), ForeignKey("jobs.id"))
    profile_id: Mapped[str] = mapped_column(String(64), ForeignKey("profiles.id"))
    selected_resume_version_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("resume_versions.id"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(32), default="queued")
    queued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_run_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    submission_artifact_ref: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    __table_args__ = (UniqueConstraint("job_id", "profile_id", name="uq_application_job_profile"),)


class ApplicationRun(Base):
    __tablename__ = "application_runs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    application_id: Mapped[str] = mapped_column(String(64), ForeignKey("applications.id"))
    job_id: Mapped[str] = mapped_column(String(64), ForeignKey("jobs.id"))
    profile_id: Mapped[str] = mapped_column(String(64), ForeignKey("profiles.id"))
    resume_version_id: Mapped[str] = mapped_column(String(64), ForeignKey("resume_versions.id"))
    status: Mapped[str] = mapped_column(String(32), default="queued")
    pause_reason: Mapped[str | None] = mapped_column(String(256), nullable=True)
    failure_code: Mapped[str | None] = mapped_column(String(128), nullable=True)
    current_step_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    profile_snapshot_ref: Mapped[str] = mapped_column(String(256))
    portal_session_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    submission_artifact_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("artifacts.id", ondelete="SET NULL"), nullable=True
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_checkpoint_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class ApplicationStep(Base):
    __tablename__ = "application_steps"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    run_id: Mapped[str] = mapped_column(String(64), ForeignKey("application_runs.id"))
    step_index: Mapped[int] = mapped_column(Integer)
    action_type: Mapped[str] = mapped_column(String(128))
    target_ref: Mapped[str] = mapped_column(String(1024), default="")
    outcome: Mapped[str] = mapped_column(String(32))
    error_code: Mapped[str | None] = mapped_column(String(128), nullable=True)
    artifact_ref: Mapped[str | None] = mapped_column(String(128), nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    __table_args__ = (UniqueConstraint("run_id", "step_index", name="uq_step_index"),)


class ManualTask(Base):
    __tablename__ = "manual_tasks"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    run_id: Mapped[str] = mapped_column(String(64), ForeignKey("application_runs.id"))
    application_id: Mapped[str] = mapped_column(String(64), ForeignKey("applications.id"))
    task_type: Mapped[str] = mapped_column(String(64))
    reason_code: Mapped[str] = mapped_column(String(128))
    status: Mapped[str] = mapped_column(String(32), default="open")
    instructions: Mapped[str] = mapped_column(Text)
    context_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class DomainPolicy(Base):
    __tablename__ = "domain_policies"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    domain: Mapped[str] = mapped_column(String(512), unique=True)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    max_concurrency: Mapped[int] = mapped_column(Integer, default=1)
    min_delay_ms: Mapped[int] = mapped_column(Integer, default=0)
    cooldown_seconds: Mapped[int] = mapped_column(Integer, default=0)
    requires_manual_before_submit: Mapped[bool] = mapped_column(Boolean, default=False)
    policy_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class DomainPacingState(Base):
    """Last outbound fetch timestamp per hostname (M5 pacing; complements domain_policies)."""

    __tablename__ = "domain_pacing_state"

    domain: Mapped[str] = mapped_column(String(512), primary_key=True)
    last_request_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class RunEvent(Base):
    """Append-only run events for replay (M2: Postgres; Mongo deferred)."""

    __tablename__ = "run_events"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    schema_version: Mapped[int] = mapped_column(Integer, default=1)
    event_name: Mapped[str] = mapped_column(String(128))
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    run_id: Mapped[str] = mapped_column(String(64), ForeignKey("application_runs.id"), index=True)
    step_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    severity: Mapped[str] = mapped_column(String(16))
    producer: Mapped[str] = mapped_column(String(128))
    payload: Mapped[dict[str, Any]] = mapped_column(JSON)
    error_code: Mapped[str | None] = mapped_column(String(128), nullable=True)
    artifact_ids: Mapped[list[Any] | None] = mapped_column(JSON, nullable=True)
    application_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    job_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    correlation_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
