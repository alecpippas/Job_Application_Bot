"""Append contract-shaped rows to run_events (EVENT_SCHEMAS.md)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from backend.core.correlation import request_id_var
from backend.core.ids import new_id
from backend.db.models import RunEvent


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def emit_event(
    db: Session,
    *,
    run_id: str,
    event_name: str,
    payload: dict[str, Any],
    producer: str,
    severity: str = "info",
    step_id: str | None = None,
    error_code: str | None = None,
    artifact_ids: list[str] | None = None,
    application_id: str | None = None,
    job_id: str | None = None,
) -> RunEvent:
    ev = RunEvent(
        id=new_id("evt"),
        schema_version=1,
        event_name=event_name,
        occurred_at=_utcnow(),
        run_id=run_id,
        step_id=step_id,
        severity=severity,
        producer=producer,
        payload=payload,
        error_code=error_code,
        artifact_ids=artifact_ids,
        application_id=application_id,
        job_id=job_id,
        correlation_id=request_id_var.get(),
        created_at=_utcnow(),
    )
    db.add(ev)
    db.flush()
    return ev
