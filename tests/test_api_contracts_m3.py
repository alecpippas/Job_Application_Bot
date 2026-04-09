"""
Contract-oriented API tests for Milestone 3 run control, run resources, and event replay.

Normative: docs/contracts/api/API_CONTRACTS.md, APPLICATION_STATE_MACHINE.md,
EVENT_SCHEMAS.md (projection fields), ERROR_CODES.md.

Background worker is stubbed in tests/conftest.py unless JOB_BOT_ENABLE_RUNTIME_WORKER_IN_TESTS=1.
"""

from __future__ import annotations

import os

import pytest

from backend.contracts.projections import ApplicationRunResource, RunEventProjection
from tests.contract_envelopes import assert_error_envelope, assert_success_envelope


def test_post_application_runs_start_resume_version_not_found_404(client, queued_application_with_resume):
    aid = queued_application_with_resume["application_id"]
    r = client.post(
        "/api/application-runs/start",
        json={"application_id": aid, "resume_version_id": "resver_nonexistent"},
    )
    assert r.status_code == 404
    assert_error_envelope(r.json(), code="RESUME_VERSION_NOT_FOUND")


def test_post_application_runs_start_missing_resume_version_422(client, queued_application_with_resume):
    """StartRunRequest.resume_version_id is required (M3-B→C: Pydantic min_length=1)."""
    aid = queued_application_with_resume["application_id"]
    r = client.post("/api/application-runs/start", json={"application_id": aid})
    assert r.status_code == 422
    err = assert_error_envelope(r.json(), code="VALIDATION_INVALID_FORMAT")
    assert err["details"].get("field_errors")


def test_post_application_runs_start_202_envelope(client, queued_application_with_resume):
    """POST /api/application-runs/start returns contract envelope and creates a queued run."""
    bundle = queued_application_with_resume
    r = client.post(
        "/api/application-runs/start",
        json={"application_id": bundle["application_id"], "resume_version_id": bundle["resume_version_id"]},
    )
    assert r.status_code == 202
    data = assert_success_envelope(r.json())
    assert data["application_id"] == bundle["application_id"]
    assert data["run_id"].startswith("run_")
    assert "status" in data


def test_pause_queued_run_forbidden_409(client, queued_application_with_resume):
    """APPLICATION_STATE_MACHINE: pause only from running, not queued."""
    bundle = queued_application_with_resume
    sr = client.post(
        "/api/application-runs/start",
        json={"application_id": bundle["application_id"], "resume_version_id": bundle["resume_version_id"]},
    )
    assert sr.status_code == 202
    run_id = sr.json()["data"]["run_id"]
    pr = client.post(f"/api/application-runs/{run_id}/pause", json={})
    assert pr.status_code == 409
    assert_error_envelope(pr.json(), code="RUN_TRANSITION_FORBIDDEN")


def test_cancel_queued_run_200(client, queued_application_with_resume):
    """Cancel from queued (or running) → cancelled with terminal semantics on application."""
    bundle = queued_application_with_resume
    sr = client.post(
        "/api/application-runs/start",
        json={"application_id": bundle["application_id"], "resume_version_id": bundle["resume_version_id"]},
    )
    assert sr.status_code == 202
    run_id = sr.json()["data"]["run_id"]
    cr = client.post(f"/api/application-runs/{run_id}/cancel")
    assert cr.status_code == 200
    data = assert_success_envelope(cr.json())
    assert data["status"] == "cancelled"
    gr = client.get(f"/api/application-runs/{run_id}")
    assert gr.status_code == 200
    run = assert_success_envelope(gr.json())
    assert run["status"] == "cancelled"
    assert run["ended_at"] is not None


def test_get_application_run_resource_matches_projection_model(client, queued_application_with_resume):
    """ApplicationRun resource fields match backend.contracts.projections.ApplicationRunResource."""
    bundle = queued_application_with_resume
    sr = client.post(
        "/api/application-runs/start",
        json={"application_id": bundle["application_id"], "resume_version_id": bundle["resume_version_id"]},
    )
    assert sr.status_code == 202
    run_id = sr.json()["data"]["run_id"]
    gr = client.get(f"/api/application-runs/{run_id}")
    run = assert_success_envelope(gr.json())
    ApplicationRunResource.model_validate(run)


def test_get_application_run_events_replay_envelope(client, queued_application_with_resume):
    """GET .../events returns paginated projections (API_CONTRACTS + EVENT_SCHEMAS fields)."""
    bundle = queued_application_with_resume
    sr = client.post(
        "/api/application-runs/start",
        json={"application_id": bundle["application_id"], "resume_version_id": bundle["resume_version_id"]},
    )
    assert sr.status_code == 202
    run_id = sr.json()["data"]["run_id"]
    er = client.get(f"/api/application-runs/{run_id}/events", params={"limit": 10})
    assert er.status_code == 200
    body = assert_success_envelope(er.json())
    assert "items" in body and "has_more" in body and "next_cursor" in body
    assert len(body["items"]) >= 1
    RunEventProjection.model_validate(body["items"][0])


def test_events_stream_not_found_404(client):
    r = client.get("/api/application-runs/run_nonexistent/events/stream")
    assert r.status_code == 404
    assert_error_envelope(r.json(), code="RUN_NOT_FOUND")


def test_resume_not_paused_forbidden_409(client, queued_application_with_resume):
    bundle = queued_application_with_resume
    sr = client.post(
        "/api/application-runs/start",
        json={"application_id": bundle["application_id"], "resume_version_id": bundle["resume_version_id"]},
    )
    assert sr.status_code == 202
    run_id = sr.json()["data"]["run_id"]
    rr = client.post(f"/api/application-runs/{run_id}/resume", json={})
    assert rr.status_code == 409
    assert_error_envelope(rr.json(), code="RUN_TRANSITION_FORBIDDEN")


@pytest.mark.playwright_ci
def test_playwright_chromium_launch_smoke():
    """Infra/QA: verify Playwright can launch Chromium (same expectation as CI)."""
    from playwright.sync_api import Error as PlaywrightError, sync_playwright

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            try:
                page = browser.new_page()
                page.goto("about:blank")
                assert page.evaluate("() => document.readyState") == "complete"
            finally:
                browser.close()
    except PlaywrightError as e:
        if "Executable doesn't exist" in str(e) and not os.environ.get("CI"):
            pytest.skip("Install browsers: playwright install chromium (see infra/PLAYWRIGHT_CI.md)")
        raise
