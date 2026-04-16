"""
Milestone 5 recovery / evidence tests (default CI — worker stubbed).

Normative: docs/milestones/MILESTONE_5.md (failure modes, evidence, recovery);
docs/contracts/events/EVENT_SCHEMAS.md; APPLICATION_STATE_MACHINE.md (D1 surface).

Seeding a paused run via DB exercises POST /resume without a live Playwright worker.
"""

from __future__ import annotations

from datetime import datetime, timezone

from backend.db.models import ApplicationRun
from backend.db.session import get_session_factory
from tests.contract_envelopes import assert_success_envelope


def _force_run_paused(run_id: str) -> None:
    factory = get_session_factory()
    db = factory()
    try:
        run = db.get(ApplicationRun, run_id)
        assert run is not None
        run.status = "paused"
        run.pause_reason = "integration_test_seed"
        run.updated_at = datetime.now(timezone.utc)
        db.commit()
    finally:
        db.close()


def test_cancel_emits_state_transitioned_for_replay(client, queued_application_with_resume):
    """M5 evidence: persisted events allow diagnosing cancel without rerunning the portal."""
    bundle = queued_application_with_resume
    sr = client.post(
        "/api/application-runs/start",
        json={"application_id": bundle["application_id"], "resume_version_id": bundle["resume_version_id"]},
    )
    assert sr.status_code == 202
    run_id = sr.json()["data"]["run_id"]
    cr = client.post(f"/api/application-runs/{run_id}/cancel")
    assert cr.status_code == 200

    er = client.get(f"/api/application-runs/{run_id}/events", params={"limit": 50})
    assert er.status_code == 200
    body = assert_success_envelope(er.json())
    names = [item["event_name"] for item in body["items"]]
    assert "run_created" in names
    assert any(
        item["event_name"] == "state_transitioned" and item.get("payload", {}).get("to") == "cancelled"
        for item in body["items"]
    )


def test_post_resume_from_paused_requeues_run_documented_d1_surface(client, queued_application_with_resume):
    """Current API: resume clears pause and sets run status to queued (M3 D1 — planner-owned vs matrix)."""
    bundle = queued_application_with_resume
    sr = client.post(
        "/api/application-runs/start",
        json={"application_id": bundle["application_id"], "resume_version_id": bundle["resume_version_id"]},
    )
    assert sr.status_code == 202
    run_id = sr.json()["data"]["run_id"]
    _force_run_paused(run_id)

    rr = client.post(f"/api/application-runs/{run_id}/resume", json={})
    assert rr.status_code == 202
    data = assert_success_envelope(rr.json())
    assert data["status"] == "queued"

    gr = client.get(f"/api/application-runs/{run_id}")
    assert gr.status_code == 200
    run = assert_success_envelope(gr.json())
    assert run["status"] == "queued"
    assert run["pause_reason"] is None

    er = client.get(f"/api/application-runs/{run_id}/events", params={"limit": 50})
    assert er.status_code == 200
    ev = assert_success_envelope(er.json())
    assert any(
        item["event_name"] == "state_transitioned"
        and item.get("payload", {}).get("to") == "queued"
        and item.get("payload", {}).get("note") is None
        for item in ev["items"]
    )


def test_resume_blocked_when_manual_tasks_open(client, queued_application_with_resume):
    """Recovery guard: MANUAL_TASKS_UNRESOLVED when open tasks exist (ERROR_CODES contract)."""
    from backend.core.ids import new_id
    from backend.db.models import ManualTask

    bundle = queued_application_with_resume
    sr = client.post(
        "/api/application-runs/start",
        json={"application_id": bundle["application_id"], "resume_version_id": bundle["resume_version_id"]},
    )
    assert sr.status_code == 202
    run_id = sr.json()["data"]["run_id"]
    _force_run_paused(run_id)

    now = datetime.now(timezone.utc)
    task_id = new_id("task")
    factory = get_session_factory()
    db = factory()
    try:
        db.add(
            ManualTask(
                id=task_id,
                run_id=run_id,
                application_id=bundle["application_id"],
                task_type="test",
                reason_code="TEST_BLOCK",
                status="open",
                instructions="block resume",
                context_json=None,
                due_at=None,
                resolved_at=None,
                created_at=now,
                updated_at=now,
            )
        )
        db.commit()
    finally:
        db.close()

    rr = client.post(f"/api/application-runs/{run_id}/resume", json={})
    assert rr.status_code == 409
    err = rr.json().get("error") or {}
    assert err.get("code") == "MANUAL_TASKS_UNRESOLVED"
