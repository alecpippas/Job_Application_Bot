"""Helpers for opt-in integration tests (see MILESTONE_5, JOB_BOT_ENABLE_RUNTIME_WORKER_IN_TESTS)."""


def ensure_runtime_observability_for_tests() -> None:
    """Attach runtime/browser structured logging; safe to call multiple times."""
    from backend.runtime.observability import ensure_runtime_observability

    ensure_runtime_observability()
