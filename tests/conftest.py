"""Pytest fixtures for API contract tests (M2, M3)."""

from __future__ import annotations

import os
import threading
from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine, text

# Stubs the background Playwright worker so run-control contract tests are not flaky
# (no queued → running race). Enable real worker with JOB_BOT_ENABLE_RUNTIME_WORKER_IN_TESTS=1.
if os.environ.get("JOB_BOT_ENABLE_RUNTIME_WORKER_IN_TESTS", "").lower() not in ("1", "true", "yes"):
    import backend.runtime.worker as _runtime_worker

    def _stub_start_worker_thread():
        stop = threading.Event()
        t = threading.Thread(name="application-run-worker-stub", daemon=True)
        return t, stop

    _runtime_worker.start_worker_thread = _stub_start_worker_thread


def _postgres_url() -> str:
    from backend.core.settings import get_settings

    return get_settings().database_url


@pytest.fixture(scope="session")
def postgres_available() -> bool:
    try:
        eng = create_engine(
            _postgres_url(),
            pool_pre_ping=True,
            connect_args={"connect_timeout": 5},
        )
        with eng.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


@pytest.fixture
def client(postgres_available: bool):
    if not postgres_available:
        pytest.skip("Postgres not reachable (start docker compose + migrations)")
    from fastapi.testclient import TestClient

    from backend.api.main import app

    with TestClient(app) as tc:
        yield tc


@pytest.fixture
def no_discovery_cooldown(monkeypatch: pytest.MonkeyPatch):
    """Avoid 429 between discovery tests in the same process."""

    def _noop() -> None:
        return None

    monkeypatch.setattr("backend.discovery.pipeline.check_discovery_cooldown", _noop)


@pytest.fixture
def queued_application_with_resume(client, postgres_available: bool):
    """Minimal Job + Application (queued) + ResumeVersion for POST /application-runs/start."""
    if not postgres_available:
        pytest.skip("Postgres not reachable (start docker compose + migrations)")

    from backend.core.ids import new_id
    from backend.db.models import Application, Artifact, Job, JobSource, Resume, ResumeVersion
    from backend.db.session import get_session_factory

    pr = client.get("/api/profile")
    assert pr.status_code == 200
    profile_id = pr.json()["data"]["id"]

    now = datetime.now(timezone.utc)
    # Full id suffix so jobs.fingerprint and (source, source_id) stay unique across tests.
    suffix = new_id("seed")
    factory = get_session_factory()
    db = factory()
    try:
        artifact_id = new_id("art")
        job_source_id = new_id("jsrc")
        job_id = new_id("job")
        resume_id = new_id("res")
        resume_version_id = new_id("resv")
        application_id = new_id("app")

        db.add(
            Artifact(
                id=artifact_id,
                content_type="application/pdf",
                size_bytes=12,
                storage_key=f"contract_tests/{suffix}.pdf",
                created_at=now,
            )
        )
        db.add(
            JobSource(
                id=job_source_id,
                source="contract_test",
                source_org_id=f"org_{suffix}",
                source_org_name="Contract Test Org",
                source_base_url="https://example.invalid",
                created_at=now,
                updated_at=now,
            )
        )
        # Session has autoflush=False; flush parents before children so FK order is not
        # sorted incorrectly (e.g. Job before JobSource by mapper name).
        db.flush()
        db.add(
            Job(
                id=job_id,
                job_source_id=job_source_id,
                canonical_url=f"https://example.invalid/jobs/{suffix}",
                title="Contract Test Role",
                company_name="Contract Test Co",
                location_text="Remote",
                is_remote=True,
                employment_type="full_time",
                description_text="Seeded for API contract tests.",
                posted_at=now,
                discovered_at=now,
                source="contract_test",
                source_id=f"src_{suffix}",
                raw_payload_artifact_ref=None,
                fingerprint=f"fp_{suffix}",
                status="discovered",
                created_at=now,
                updated_at=now,
            )
        )
        db.flush()
        db.add(
            Resume(
                id=resume_id,
                profile_id=profile_id,
                name="Contract Test Resume",
                is_default=True,
                status="active",
                created_at=now,
                updated_at=now,
            )
        )
        db.flush()
        db.add(
            ResumeVersion(
                id=resume_version_id,
                resume_id=resume_id,
                version_number=1,
                artifact_id=artifact_id,
                artifact_path=f"contract_tests/{suffix}.pdf",
                file_name="resume.pdf",
                mime_type="application/pdf",
                file_size_bytes=12,
                sha256="a" * 64,
                parsed_text_ref=None,
                created_at=now,
                updated_at=now,
            )
        )
        db.flush()
        db.add(
            Application(
                id=application_id,
                job_id=job_id,
                profile_id=profile_id,
                selected_resume_version_id=resume_version_id,
                status="queued",
                queued_at=now,
                submitted_at=None,
                last_run_id=None,
                submission_artifact_ref=None,
                created_at=now,
                updated_at=now,
            )
        )
        db.commit()
    finally:
        db.close()

    return {
        "application_id": application_id,
        "job_id": job_id,
        "resume_version_id": resume_version_id,
        "profile_id": profile_id,
    }
