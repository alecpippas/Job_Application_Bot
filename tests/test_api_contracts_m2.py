"""
Contract-style API tests for Milestone 2 and M2.1 discovery extensions: envelope shape,
pagination keys, documented error codes, key HTTP status codes, and discovery intent validation.

Health (`GET /health`) is intentionally outside the `/api` JSON envelope per implementation.

Discovery: legacy env-based POST (no `intent`) is covered by the dry-run monkeypatch test;
invalid `intent` maps to `DISCOVERY_INTENT_INVALID` per ERROR_CODES / API_CONTRACTS.
"""

from __future__ import annotations

import pytest


def assert_success_envelope(body: dict) -> dict:
    assert "data" in body
    assert "error" in body
    assert body["error"] is None
    assert "meta" in body
    meta = body["meta"]
    assert meta.get("request_id", "").startswith("req_")
    assert "timestamp" in meta
    assert isinstance(meta["timestamp"], str)
    return body["data"]


def assert_error_envelope(body: dict, *, code: str | None = None) -> dict:
    assert body.get("data") is None
    assert "error" in body and body["error"] is not None
    err = body["error"]
    assert "code" in err and "message" in err and "details" in err
    if code is not None:
        assert err["code"] == code
    assert "meta" in body
    return err


def test_health_not_api_envelope(client):
    """Plain health payload (not wrapped like /api/*)."""
    r = client.get("/health")
    assert r.status_code == 200
    j = r.json()
    assert j.get("status") == "ok"
    assert "timestamp" in j


def test_get_profile_success_envelope(client):
    r = client.get("/api/profile")
    assert r.status_code == 200
    data = assert_success_envelope(r.json())
    assert "id" in data and data["id"].startswith("profile_")
    assert "email" in data
    assert "location" in data


def test_patch_profile_invalid_email_422(client):
    r = client.patch("/api/profile", json={"email": "not-an-email"})
    assert r.status_code == 422
    err = assert_error_envelope(r.json(), code="VALIDATION_INVALID_FORMAT")
    assert err["details"]


def test_patch_job_preferences_invalid_enum_422(client):
    r = client.patch("/api/job-preferences", json={"remote_preference": "nope"})
    assert r.status_code == 422
    assert_error_envelope(r.json(), code="VALIDATION_INVALID_ENUM")


def test_jobs_invalid_sort_400(client):
    r = client.get("/api/jobs", params={"sort": "invalid"})
    assert r.status_code == 400
    assert_error_envelope(r.json(), code="VALIDATION_INVALID_QUERY")


def test_jobs_pagination_envelope(client):
    r = client.get("/api/jobs", params={"limit": 1})
    assert r.status_code == 200
    data = assert_success_envelope(r.json())
    assert "items" in data
    assert "has_more" in data
    assert "next_cursor" in data
    assert isinstance(data["items"], list)


def test_applications_pagination_envelope(client):
    r = client.get("/api/applications", params={"limit": 5})
    assert r.status_code == 200
    data = assert_success_envelope(r.json())
    assert "items" in data and "has_more" in data and "next_cursor" in data


def test_discovery_run_not_found_404(client):
    r = client.get("/api/discovery-runs/disc_run_nonexistent")
    assert r.status_code == 404
    assert_error_envelope(r.json(), code="DISCOVERY_RUN_NOT_FOUND")


def test_application_not_found_404(client):
    r = client.get("/api/applications/app_nonexistent")
    assert r.status_code == 404
    assert_error_envelope(r.json(), code="APPLICATION_NOT_FOUND")


def test_run_not_found_404(client):
    r = client.get("/api/application-runs/run_nonexistent")
    assert r.status_code == 404
    assert_error_envelope(r.json(), code="RUN_NOT_FOUND")


def test_job_queue_not_found_404(client):
    r = client.post("/api/jobs/job_nonexistent/queue", json={})
    assert r.status_code == 404
    assert_error_envelope(r.json(), code="JOB_NOT_FOUND")


def test_post_discovery_invalid_intent_422(client, no_discovery_cooldown):
    r = client.post("/api/discovery-runs", json={"intent": {"mode": "full"}})
    assert r.status_code == 422
    assert_error_envelope(r.json(), code="DISCOVERY_INTENT_INVALID")


def test_post_discovery_202_envelope(client, no_discovery_cooldown, monkeypatch: pytest.MonkeyPatch):
    async def fake_collect(*, sources=None, max_jobs=None):
        return [], 1

    monkeypatch.setattr("backend.discovery.pipeline.collect_normalized_jobs", fake_collect)

    r = client.post("/api/discovery-runs", json={"dry_run": True})
    assert r.status_code == 202
    data = assert_success_envelope(r.json())
    assert data.get("status") == "queued"
    assert "discovery_run_id" in data
    dr_id = data["discovery_run_id"]

    gr = client.get(f"/api/discovery-runs/{dr_id}")
    assert gr.status_code == 200
    d = assert_success_envelope(gr.json())
    assert d.get("status") == "completed"
    assert d.get("phase") == "completed"
    # M2.1 GET discovery run shape (nullable fields allowed)
    for key in (
        "sub_phase",
        "resolution_strategy",
        "intent_summary",
        "companies_targeted",
        "companies_resolved",
        "boards_resolved",
        "companies_failed",
        "robots_denied_count",
    ):
        assert key in d
