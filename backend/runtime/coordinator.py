"""Run coordinator: observe → plan → act → verify → checkpoint (RUNTIME_CONTRACTS, APPLICATION_STATE_MACHINE)."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.browser.captcha import detect_captcha
from backend.browser.executor import ActionExecutionError, execute_action
from backend.browser.observer import observe_page
from backend.browser.playwright_driver import PlaywrightDriver
from backend.browser.verifier import verify_submission
from backend.core.correlation import correlation_scope
from backend.core.ids import new_id
from backend.db.models import (
    AnswerBankEntry,
    Application,
    ApplicationRun,
    ApplicationStep,
    Artifact,
    Job,
    ManualTask,
    Profile,
    RunEvent,
)
from backend.runtime.artifact_policy import (
    ArtifactSizeExceededError,
    get_artifact_policy,
    should_capture_dom_snapshot,
    should_capture_screenshot,
)
from backend.runtime.blob_store import save_bytes
from backend.runtime.checkpoint import RunCheckpoint
from backend.runtime.event_log import emit_event
from backend.runtime.observability import runtime_step_scope
from backend.runtime.llm_planner import maybe_resolve_field
from backend.runtime.planner import plan_next_step
from backend.runtime.state_machine import assert_transition
from backend.storage.artifacts import artifact_absolute_path

logger = logging.getLogger(__name__)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def load_latest_checkpoint(db: Session, run_id: str) -> RunCheckpoint | None:
    evs = (
        db.execute(
            select(RunEvent)
            .where(RunEvent.run_id == run_id, RunEvent.event_name == "artifact_created")
            .order_by(RunEvent.occurred_at.desc())
        )
        .scalars()
        .all()
    )
    for ev in evs:
        p = ev.payload or {}
        if p.get("artifact_type") == "checkpoint":
            aid = p.get("artifact_id")
            if not aid:
                continue
            art = db.get(Artifact, aid)
            if not art:
                continue
            path = artifact_absolute_path(art)
            if not path.is_file():
                continue
            cp = RunCheckpoint.from_json_bytes(path.read_bytes())
            logger.info(
                "resume_from_checkpoint run_id=%s step_index=%s phase=%s",
                run_id,
                cp.step_index,
                cp.phase,
            )
            return cp
    return None


def persist_checkpoint(db: Session, run: ApplicationRun, cp: RunCheckpoint) -> Artifact:
    rel = f"checkpoints/{run.id}"
    art = save_bytes(
        db,
        file_bytes=cp.to_json_bytes(),
        content_type="application/json",
        relative_dir=rel,
        filename_suffix=".json",
    )
    run.last_checkpoint_at = _utcnow()
    run.updated_at = _utcnow()
    emit_event(
        db,
        run_id=run.id,
        event_name="artifact_created",
        producer="runtime.coordinator",
        severity="info",
        payload={
            "artifact_id": art.id,
            "artifact_type": "checkpoint",
            "content_type": art.content_type,
            "size_bytes": art.size_bytes,
            "retention_hint": get_artifact_policy().retention_hint,
        },
        artifact_ids=[art.id],
        application_id=run.application_id,
        job_id=run.job_id,
    )
    db.flush()
    return art


def _screenshot_artifact(db: Session, run: ApplicationRun, png: bytes) -> str:
    pol = get_artifact_policy()
    art = save_bytes(
        db,
        file_bytes=png,
        content_type="image/png",
        relative_dir=f"screenshots/{run.id}",
        filename_suffix=".png",
        max_bytes=pol.max_screenshot_bytes,
    )
    emit_event(
        db,
        run_id=run.id,
        event_name="artifact_created",
        producer="browser.observer",
        severity="debug",
        payload={
            "artifact_id": art.id,
            "artifact_type": "screenshot",
            "content_type": art.content_type,
            "size_bytes": art.size_bytes,
            "retention_hint": pol.retention_hint,
        },
        artifact_ids=[art.id],
        application_id=run.application_id,
        job_id=run.job_id,
    )
    return art.id


def _dom_snapshot_artifact(db: Session, run: ApplicationRun, html_bytes: bytes) -> str:
    pol = get_artifact_policy()
    art = save_bytes(
        db,
        file_bytes=html_bytes,
        content_type="text/html",
        relative_dir=f"dom_snapshots/{run.id}",
        filename_suffix=".html",
        max_bytes=pol.max_dom_snapshot_bytes,
    )
    emit_event(
        db,
        run_id=run.id,
        event_name="artifact_created",
        producer="browser.observer",
        severity="debug",
        payload={
            "artifact_id": art.id,
            "artifact_type": "dom_snapshot",
            "content_type": art.content_type,
            "size_bytes": art.size_bytes,
            "retention_hint": pol.retention_hint,
        },
        artifact_ids=[art.id],
        application_id=run.application_id,
        job_id=run.job_id,
    )
    return art.id


def _transition(
    db: Session,
    run: ApplicationRun,
    *,
    from_state: str,
    to_state: str,
    trigger: str,
    owner: str,
    pause_reason: str | None = None,
    error_code: str | None = None,
) -> None:
    assert_transition(from_state, to_state)
    run.status = to_state
    run.updated_at = _utcnow()
    if to_state in ("submitted", "failed", "cancelled"):
        run.ended_at = _utcnow()
    else:
        run.ended_at = None
    if to_state != "paused":
        run.pause_reason = None
    else:
        run.pause_reason = pause_reason
    if to_state == "submitted":
        run.failure_code = None
    elif error_code:
        run.failure_code = error_code
    payload: dict[str, Any] = {
        "from_state": from_state,
        "to_state": to_state,
        "trigger": trigger,
        "owner": owner,
    }
    if pause_reason:
        payload["pause_reason"] = pause_reason
    if error_code:
        payload["error_code"] = error_code
    emit_event(
        db,
        run_id=run.id,
        event_name="state_transitioned",
        producer="runtime.coordinator",
        severity="warn" if to_state == "paused" else "info",
        payload=payload,
        application_id=run.application_id,
        job_id=run.job_id,
        error_code=error_code if to_state in ("failed", "paused") else None,
    )


def execute_run(db: Session, run_id: str, driver: PlaywrightDriver) -> None:
    run = db.get(ApplicationRun, run_id)
    if not run or run.status != "running":
        return
    job = db.get(Job, run.job_id)
    app = db.get(Application, run.application_id)
    profile = db.get(Profile, run.profile_id)
    if not job or not app or not profile:
        _fail(db, run, "SYSTEM_INTERNAL_ERROR", "Missing job/application/profile")
        return

    with correlation_scope(run_id=run_id):
        _execute_run_body(db, run, job, app, profile, driver)


def _execute_run_body(
    db: Session,
    run: ApplicationRun,
    job: Job,
    app: Application,
    profile: Profile,
    driver: PlaywrightDriver,
) -> None:
    answers = (
        db.execute(
            select(AnswerBankEntry).where(
                AnswerBankEntry.profile_id == profile.id,
                AnswerBankEntry.status == "active",
            )
        )
        .scalars()
        .all()
    )

    cp = load_latest_checkpoint(db, run.id)
    if cp is None:
        cp = RunCheckpoint(
            run_id=run.id,
            step_index=0,
            apply_url=job.canonical_url,
            page_fingerprint=None,
            phase="navigate",
        )
    filled = set(cp.filled_field_ids)

    page = driver.new_page()
    page_id = new_id("page")
    observation_index = 0

    def llm_decide(f: dict[str, Any], observed: dict[str, Any], prof: Any, ans: list[Any]) -> Any:
        return maybe_resolve_field(f, observed, prof, ans)

    try:
        for _ in range(200):
            db.refresh(run)
            if run.status in ("cancelled", "paused", "submitted", "failed"):
                return
            if run.status != "running":
                return

            if cp.phase == "verify":
                page.wait_for_timeout(400)
                ok, conf_val, _evidence = verify_submission(page, expected={"type": "submission_success"})
                if ok:
                    eid = _screenshot_artifact(db, run, page.screenshot(full_page=False))
                    emit_event(
                        db,
                        run_id=run.id,
                        event_name="run_submitted",
                        producer="runtime.verifier",
                        severity="info",
                        payload={
                            "confirmation_type": "text_match",
                            "confirmation_value": conf_val,
                            "evidence_artifact_ids": [eid],
                        },
                        artifact_ids=[eid],
                        application_id=run.application_id,
                        job_id=run.job_id,
                    )
                    _transition(
                        db,
                        run,
                        from_state="running",
                        to_state="submitted",
                        trigger="submission_verified",
                        owner="runtime.verifier",
                    )
                    app.status = "submitted"
                    app.submitted_at = _utcnow()
                    app.updated_at = _utcnow()
                    app.submission_artifact_ref = eid
                    run.submission_artifact_id = eid
                    cp.verified_submission = True
                    persist_checkpoint(db, run, cp)
                    db.commit()
                    return
                cp.recovery_attempts += 1
                emit_event(
                    db,
                    run_id=run.id,
                    event_name="recovery_attempted",
                    producer="runtime.recovery",
                    severity="warn",
                    payload={
                        "recovery_id": new_id("rec"),
                        "trigger_error_code": "SYSTEM_INTERNAL_ERROR",
                        "strategy": "retry_verification",
                        "result": "failed",
                        "attempt_index": cp.recovery_attempts,
                        "max_attempts": 3,
                    },
                    error_code="SYSTEM_INTERNAL_ERROR",
                    application_id=run.application_id,
                    job_id=run.job_id,
                )
                persist_checkpoint(db, run, cp)
                if cp.recovery_attempts >= 3:
                    _pause_manual(
                        db,
                        run,
                        "recovery_failed",
                        "RECOVERY_FAILED",
                        "Submission could not be verified after retries.",
                    )
                    return
                db.commit()
                continue

            observed = observe_page(page, run_id=run.id, page_id=page_id)
            cap = detect_captcha(page, run_id=run.id)
            if cap and cap.requires_manual:
                _pause_captcha(db, run, cap)
                return

            u = (job.canonical_url or "").lower()
            if not u.startswith("file:"):
                purl = page.url.lower()
                if "/login" in purl or "sign-in" in purl or "/signin" in purl:
                    emit_event(
                        db,
                        run_id=run.id,
                        event_name="auth_challenge_detected",
                        producer="runtime.auth",
                        severity="warn",
                        payload={"challenge_type": "login", "error_code": "AUTH_MFA_REQUIRED"},
                        error_code="AUTH_MFA_REQUIRED",
                        application_id=run.application_id,
                        job_id=run.job_id,
                    )
                    _pause_manual(
                        db,
                        run,
                        "manual_auth",
                        "AUTH_MFA_REQUIRED",
                        "Login or MFA is required before applying.",
                    )
                    return

            observation_index += 1
            pol = get_artifact_policy()
            shot_id: str | None = None
            shot_artifact_ids: list[str] | None = None
            if should_capture_screenshot(observation_index=observation_index, policy=pol):
                try:
                    png = page.screenshot(full_page=False)
                    shot_id = _screenshot_artifact(db, run, png)
                    shot_artifact_ids = [shot_id]
                except ArtifactSizeExceededError:
                    logger.warning(
                        "screenshot skipped: exceeds cap (ARTIFACT_UPLOAD_FAILED) run_id=%s",
                        run.id,
                    )
            if should_capture_dom_snapshot(observation_index=observation_index, policy=pol):
                try:
                    raw_html = page.content().encode("utf-8")
                    if len(raw_html) > pol.max_dom_snapshot_bytes:
                        raw_html = raw_html[: pol.max_dom_snapshot_bytes]
                    dom_aid = _dom_snapshot_artifact(db, run, raw_html)
                    observed["raw_dom_artifact_id"] = dom_aid
                except ArtifactSizeExceededError:
                    logger.warning("dom_snapshot skipped: size cap")

            po_payload: dict[str, Any] = {
                "page_id": observed["page_id"],
                "url": observed["url"],
                "page_fingerprint": observed["page_fingerprint"],
                "field_count": len(observed.get("form_fields") or []),
                "validation_message_count": len(observed.get("validation_messages") or []),
            }
            if observed.get("raw_dom_artifact_id"):
                po_payload["raw_dom_artifact_id"] = observed["raw_dom_artifact_id"]
            emit_event(
                db,
                run_id=run.id,
                event_name="page_observed",
                producer="browser.observer",
                severity="info",
                payload=po_payload,
                artifact_ids=shot_artifact_ids,
                application_id=run.application_id,
                job_id=run.job_id,
            )

            plan = plan_next_step(
                phase=cp.phase,
                observed=observed,
                profile=profile,
                answer_rows=answers,
                filled=filled,
                apply_url=cp.apply_url or job.canonical_url,
                submitted_clicked=cp.submitted_clicked,
                llm_decide=llm_decide,
            )

            if plan.kind == "noop":
                db.commit()
                continue

            if plan.kind == "pause_llm":
                _pause_manual(
                    db,
                    run,
                    plan.pause_reason or "low_confidence",
                    plan.error_code or "LLM_LOW_CONFIDENCE",
                    plan.blocking_summary or "Planner paused",
                )
                return

            if plan.kind == "pause_recovery":
                _pause_manual(
                    db,
                    run,
                    "recovery_failed",
                    plan.error_code or "SYSTEM_INTERNAL_ERROR",
                    plan.blocking_summary or "Recovery failed",
                )
                return

            action = plan.action
            assert action is not None
            step_id = new_id("step")
            action["step_id"] = step_id
            action["run_id"] = run.id

            with runtime_step_scope(step_id):
                emit_event(
                    db,
                    run_id=run.id,
                    event_name="action_planned",
                    producer="runtime.planner",
                    severity="info",
                    step_id=step_id,
                    payload={
                        "action_id": action["action_id"],
                        "action_type": action["action_type"],
                        "target_ref": action["target_ref"],
                        "expected_postcondition": action.get("expected_postcondition"),
                        "origin": action.get("origin", "deterministic"),
                        "safety_level": action.get("safety_level"),
                    },
                    application_id=run.application_id,
                    job_id=run.job_id,
                )

                try:
                    result = execute_action(
                        page,
                        run_id=run.id,
                        page_id=page_id,
                        action=action,
                        observed=observed,
                    )
                except ActionExecutionError as e:
                    _record_step(
                        db,
                        run,
                        step_id,
                        action,
                        outcome="failed",
                        error_code=e.code,
                    )
                    emit_event(
                        db,
                        run_id=run.id,
                        event_name="action_failed",
                        producer="browser.executor",
                        severity="error",
                        step_id=step_id,
                        payload={
                            "action_id": action["action_id"],
                            "step_id": step_id,
                            "action_type": action["action_type"],
                            "outcome": "failed",
                            "error_code": e.code,
                            "retryable": e.retryable,
                        },
                        error_code=e.code,
                        application_id=run.application_id,
                        job_id=run.job_id,
                    )
                    emit_event(
                        db,
                        run_id=run.id,
                        event_name="recovery_attempted",
                        producer="runtime.recovery",
                        severity="warn",
                        step_id=step_id,
                        payload={
                            "recovery_id": new_id("rec"),
                            "trigger_error_code": e.code,
                            "strategy": "none",
                            "result": "failed",
                            "attempt_index": 1,
                            "max_attempts": 1,
                        },
                        error_code=e.code,
                        application_id=run.application_id,
                        job_id=run.job_id,
                    )
                    _pause_manual(
                        db,
                        run,
                        "recovery_failed",
                        e.code,
                        "Action failed; automated recovery not implemented for this path.",
                    )
                    return

                duration_ms = int((result.get("duration_ms") or 0))
                new_obs = result.get("new_observation") or observed
                emit_event(
                    db,
                    run_id=run.id,
                    event_name="action_executed",
                    producer="browser.executor",
                    severity="info",
                    step_id=step_id,
                    payload={
                        "action_id": action["action_id"],
                        "step_id": step_id,
                        "action_type": action["action_type"],
                        "outcome": "succeeded",
                        "postcondition_satisfied": True,
                        "duration_ms": duration_ms,
                        "new_page_fingerprint": new_obs.get("page_fingerprint"),
                    },
                    application_id=run.application_id,
                    job_id=run.job_id,
                )

                _record_step(db, run, step_id, action, outcome="succeeded", error_code=None)
                run.current_step_id = step_id

                if action["action_type"] == "goto_url":
                    cp.phase = "fill"
                if action["action_type"] == "submit_form":
                    cp.submitted_clicked = True
                    cp.phase = "verify"

                # Refresh filled from latest observation
                for f in new_obs.get("form_fields") or []:
                    if f.get("current_value"):
                        filled.add(f["field_id"])
                cp.filled_field_ids = sorted(filled)
                cp.step_index = (cp.step_index or 0) + 1
                cp.page_fingerprint = new_obs.get("page_fingerprint")
                persist_checkpoint(db, run, cp)
                db.commit()

    except Exception as e:
        logger.exception("run failed")
        db.rollback()
        run = db.get(ApplicationRun, run.id)
        if run and run.status == "running":
            _fail(db, run, "SYSTEM_INTERNAL_ERROR", str(e)[:500])
    finally:
        try:
            page.close()
        except Exception:
            pass


def _record_step(
    db: Session,
    run: ApplicationRun,
    step_id: str,
    action: dict[str, Any],
    *,
    outcome: str,
    error_code: str | None,
) -> None:
    nxt = (db.execute(select(func.max(ApplicationStep.step_index)).where(ApplicationStep.run_id == run.id)).scalar() or 0) + 1
    st = ApplicationStep(
        id=step_id,
        run_id=run.id,
        step_index=nxt,
        action_type=action["action_type"],
        target_ref=str(action.get("target_ref") or ""),
        outcome=outcome,
        error_code=error_code,
        artifact_ref=None,
        occurred_at=_utcnow(),
        created_at=_utcnow(),
        updated_at=_utcnow(),
    )
    db.add(st)


def _pause_captcha(db: Session, run: ApplicationRun, cap: Any) -> None:
    task = ManualTask(
        id=new_id("task"),
        run_id=run.id,
        application_id=run.application_id,
        task_type="captcha",
        reason_code="CAPTCHA_DETECTED",
        status="open",
        instructions="Solve CAPTCHA in the browser session and resume the run.",
        context_json={"challenge_id": cap.challenge_id, "challenge_type": cap.challenge_type},
        due_at=None,
        resolved_at=None,
        created_at=_utcnow(),
        updated_at=_utcnow(),
    )
    db.add(task)
    emit_event(
        db,
        run_id=run.id,
        event_name="captcha_detected",
        producer="runtime.captcha",
        severity="warn",
        payload={
            "challenge_id": cap.challenge_id,
            "challenge_type": cap.challenge_type,
            "requires_manual": True,
        },
        error_code="CAPTCHA_DETECTED",
        application_id=run.application_id,
        job_id=run.job_id,
    )
    emit_event(
        db,
        run_id=run.id,
        event_name="manual_task_created",
        producer="runtime.coordinator",
        severity="warn",
        payload={
            "task_id": task.id,
            "task_type": task.task_type,
            "reason_code": task.reason_code,
            "instructions": task.instructions,
        },
        error_code="CAPTCHA_DETECTED",
        application_id=run.application_id,
        job_id=run.job_id,
    )
    emit_event(
        db,
        run_id=run.id,
        event_name="run_paused",
        producer="runtime.coordinator",
        severity="warn",
        payload={
            "pause_reason": "captcha",
            "blocking_summary": "CAPTCHA requires manual resolution.",
            "manual_task_ids": [task.id],
        },
        error_code="CAPTCHA_DETECTED",
        application_id=run.application_id,
        job_id=run.job_id,
    )
    _transition(
        db,
        run,
        from_state="running",
        to_state="paused",
        trigger="captcha_detected",
        owner="runtime.coordinator",
        pause_reason="captcha",
        error_code="CAPTCHA_DETECTED",
    )
    db.commit()


def _pause_manual(
    db: Session,
    run: ApplicationRun,
    pause_reason: str,
    error_code: str,
    summary: str,
) -> None:
    task = ManualTask(
        id=new_id("task"),
        run_id=run.id,
        application_id=run.application_id,
        task_type="operator",
        reason_code=error_code,
        status="open",
        instructions=summary[:4000],
        context_json={"pause_reason": pause_reason},
        due_at=None,
        resolved_at=None,
        created_at=_utcnow(),
        updated_at=_utcnow(),
    )
    db.add(task)
    emit_event(
        db,
        run_id=run.id,
        event_name="manual_task_created",
        producer="runtime.coordinator",
        severity="warn",
        payload={
            "task_id": task.id,
            "task_type": task.task_type,
            "reason_code": error_code,
            "instructions": task.instructions,
        },
        error_code=error_code,
        application_id=run.application_id,
        job_id=run.job_id,
    )
    emit_event(
        db,
        run_id=run.id,
        event_name="run_paused",
        producer="runtime.coordinator",
        severity="warn",
        payload={"pause_reason": pause_reason, "blocking_summary": summary},
        error_code=error_code,
        application_id=run.application_id,
        job_id=run.job_id,
    )
    _transition(
        db,
        run,
        from_state="running",
        to_state="paused",
        trigger="runtime_pause",
        owner="runtime.coordinator",
        pause_reason=pause_reason,
        error_code=error_code,
    )
    db.commit()


def _fail(db: Session, run: ApplicationRun, code: str, summary: str) -> None:
    emit_event(
        db,
        run_id=run.id,
        event_name="run_failed",
        producer="runtime.coordinator",
        severity="error",
        payload={
            "error_code": code,
            "failure_stage": "act",
            "summary": summary,
            "requires_manual_intervention": False,
        },
        error_code=code,
        application_id=run.application_id,
        job_id=run.job_id,
    )
    _transition(
        db,
        run,
        from_state="running",
        to_state="failed",
        trigger="runtime_error",
        owner="runtime.coordinator",
        error_code=code,
    )
    db.commit()
