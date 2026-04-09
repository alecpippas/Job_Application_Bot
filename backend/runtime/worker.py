"""Background worker: claim queued runs and execute Playwright coordinator loop."""

from __future__ import annotations

import logging
import threading
import time

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.browser.playwright_driver import PlaywrightDriver
from backend.db.models import ApplicationRun
from backend.runtime.constants import WORKER_IDLE_POLL_S
from backend.runtime.coordinator import execute_run
from backend.runtime.event_log import emit_event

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


def worker_loop(stop: threading.Event) -> None:
    from backend.db.session import get_session_factory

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
        driver = PlaywrightDriver(headless=True)
        driver.start()
        try:
            execute_run(db2, rid, driver)
            db2.commit()
        except Exception:
            logger.exception("execute_run failed")
            try:
                db2.rollback()
            except Exception:
                pass
        finally:
            try:
                driver.stop()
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
