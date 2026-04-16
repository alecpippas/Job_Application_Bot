"""Background worker: claim queued runs and execute Playwright coordinator loop."""

from __future__ import annotations

import logging
import tempfile
import threading
import time
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.browser.playwright_driver import PlaywrightDriver
from backend.core.correlation import correlation_scope
from backend.db.models import ApplicationRun
from backend.runtime.artifact_policy import get_artifact_policy, should_sample_trace
from backend.runtime.blob_store import save_bytes
from backend.runtime.constants import WORKER_IDLE_POLL_S
from backend.runtime.coordinator import execute_run
from backend.runtime.event_log import emit_event
from backend.runtime.observability import ensure_runtime_observability

logger = logging.getLogger(__name__)


def _utcnow():
    from datetime import datetime, timezone

    return datetime.now(timezone.utc)


def try_claim_next_run(db: Session) -> str | None:
    """Atomically claim one queued run (queued → running) with SKIP LOCKED."""
    stmt = (
        select(ApplicationRun)
        .where(ApplicationRun.status == "queued")
        .order_by(ApplicationRun.created_at.asc())
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    run = db.execute(stmt).scalars().first()
    if not run:
        return None
    emit_event(
        db,
        run_id=run.id,
        event_name="state_transitioned",
        producer="runtime.coordinator",
        severity="info",
        payload={
            "from_state": "queued",
            "to_state": "running",
            "trigger": "worker_claim",
            "owner": "runtime.coordinator",
        },
        application_id=run.application_id,
        job_id=run.job_id,
    )
    run.status = "running"
    if run.started_at is None:
        run.started_at = _utcnow()
    run.updated_at = _utcnow()
    db.flush()
    return run.id


def _persist_trace_zip(db: Session, run: ApplicationRun, trace_bytes: bytes) -> None:
    pol = get_artifact_policy()
    if len(trace_bytes) > pol.max_trace_bytes:
        logger.warning(
            "trace dropped: exceeds cap (ARTIFACT_UPLOAD_FAILED) run_id=%s size=%s",
            run.id,
            len(trace_bytes),
        )
        return
    art = save_bytes(
        db,
        file_bytes=trace_bytes,
        content_type="application/zip",
        relative_dir=f"traces/{run.id}",
        filename_suffix=".zip",
        max_bytes=pol.max_trace_bytes,
    )
    emit_event(
        db,
        run_id=run.id,
        event_name="artifact_created",
        producer="runtime.coordinator",
        severity="debug",
        payload={
            "artifact_id": art.id,
            "artifact_type": "trace",
            "content_type": art.content_type,
            "size_bytes": art.size_bytes,
            "retention_hint": pol.retention_hint,
        },
        artifact_ids=[art.id],
        application_id=run.application_id,
        job_id=run.job_id,
    )


def worker_loop(stop: threading.Event) -> None:
    from backend.db.session import get_session_factory

    ensure_runtime_observability()
    factory = get_session_factory()
    while not stop.is_set():
        db = factory()
        rid: str | None = None
        try:
            rid = try_claim_next_run(db)
            if not rid:
                db.commit()
                time.sleep(WORKER_IDLE_POLL_S)
                continue
            db.commit()
        except Exception:
            logger.exception("claim failed")
            try:
                db.rollback()
            except Exception:
                pass
            time.sleep(WORKER_IDLE_POLL_S)
            continue
        finally:
            try:
                db.close()
            except Exception:
                pass

        db2 = factory()
        trace_zip: Path | None = None
        if should_sample_trace(run_id=rid):
            trace_zip = Path(tempfile.gettempdir()) / f"jobbot-trace-{rid}.zip"
        driver = PlaywrightDriver(headless=True, trace_zip_path=trace_zip)
        driver.start()
        try:
            with correlation_scope(run_id=rid):
                execute_run(db2, rid, driver)
                db2.commit()
        except Exception:
            logger.exception("execute_run failed")
            try:
                db2.rollback()
            except Exception:
                pass
        finally:
            trace_bytes: bytes | None = None
            try:
                trace_bytes = driver.stop()
            except Exception:
                logger.exception("driver.stop failed")
            if trace_bytes and rid:
                try:
                    with correlation_scope(run_id=rid):
                        run = db2.get(ApplicationRun, rid)
                        if run:
                            _persist_trace_zip(db2, run, trace_bytes)
                            db2.commit()
                except Exception:
                    logger.exception("trace persist failed")
                    try:
                        db2.rollback()
                    except Exception:
                        pass
            try:
                db2.close()
            except Exception:
                pass


def start_worker_thread() -> tuple[threading.Thread, threading.Event]:
    stop = threading.Event()
    t = threading.Thread(target=worker_loop, args=(stop,), name="application-run-worker", daemon=True)
    t.start()
    return t, stop
