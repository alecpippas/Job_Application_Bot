"""Serialized shapes for run events and run resources (EVENT_SCHEMAS.md, API_CONTRACTS.md)."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


def run_event_to_projection(ev: Any) -> dict[str, Any]:
    """Map a persisted run event row to the replay / SSE projection dict."""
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


def application_run_to_resource(run: Any) -> dict[str, Any]:
    """Map an application_runs row to the ApplicationRun API resource dict."""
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


class RunEventProjection(BaseModel):
    """Pydantic mirror of the run event replay / SSE payload (API_CONTRACTS.md)."""

    model_config = ConfigDict(extra="forbid")

    schema_version: int
    event_id: str
    event_name: str
    occurred_at: str
    run_id: str
    step_id: str | None = None
    severity: str
    producer: str
    error_code: str | None = None
    artifact_ids: list[Any] | None = None
    application_id: str | None = None
    job_id: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)


class ApplicationRunResource(BaseModel):
    """Pydantic mirror of the ApplicationRun resource (API_CONTRACTS.md)."""

    model_config = ConfigDict(extra="forbid")

    id: str
    application_id: str
    job_id: str
    profile_id: str
    resume_version_id: str
    status: str
    pause_reason: str | None = None
    failure_code: str | None = None
    current_step_id: str | None = None
    profile_snapshot_ref: str
    last_checkpoint_at: str | None = None
    portal_session_id: str | None = None
    submission_artifact_id: str | None = None
    started_at: str | None = None
    ended_at: str | None = None
    updated_at: str
