"""
Opt-in integration checks when JOB_BOT_ENABLE_RUNTIME_WORKER_IN_TESTS=1.

See infra/TEST_MATRIX.md — default PR CI keeps the worker stubbed in tests/conftest.py.
This module only runs when the real worker entrypoint is active (manual / opt-in CI).
"""

from __future__ import annotations

import os

import pytest

from backend.runtime.test_support import ensure_runtime_observability_for_tests


def _worker_env_enabled() -> bool:
    return os.environ.get("JOB_BOT_ENABLE_RUNTIME_WORKER_IN_TESTS", "").lower() in ("1", "true", "yes")


pytestmark = pytest.mark.skipif(
    not _worker_env_enabled(),
    reason="Set JOB_BOT_ENABLE_RUNTIME_WORKER_IN_TESTS=1 (see infra/TEST_MATRIX.md)",
)


@pytest.mark.integration_worker
def test_runtime_worker_entrypoint_not_stubbed():
    """Sanity: opt-in env leaves backend.runtime.worker.start_worker_thread intact (no portal I/O)."""
    import backend.runtime.worker as w

    assert w.start_worker_thread.__name__ != "_stub_start_worker_thread"


@pytest.mark.integration_worker
def test_observability_helpers_idempotent():
    """Wiring check for backend.runtime.test_support (M5 observability hooks)."""
    ensure_runtime_observability_for_tests()
    ensure_runtime_observability_for_tests()
