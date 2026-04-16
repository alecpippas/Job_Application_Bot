"""Runtime/browser structured logging (M5): step context without duplicating backend-wide log lines.

Uses a dedicated handler on `backend.runtime` and `backend.browser` with `propagate=False` so
records include `step_id` from contextvars (EVENT_SCHEMAS.md step-scoped events; RUNTIME_CONTRACTS).
"""

from __future__ import annotations

import json
import logging
import sys
from contextlib import contextmanager
from contextvars import ContextVar, Token
from datetime import datetime, timezone
from typing import Any, Iterator

from backend.core.correlation import discovery_run_id_var, request_id_var, run_id_var
from backend.core.logging_config import SecretRedactingFilter, redact_message
from backend.core.settings import get_settings

step_id_var: ContextVar[str | None] = ContextVar("step_id", default=None)

_runtime_obs_configured = False


class RuntimeJsonFormatter(logging.Formatter):
    """JSON lines with correlation + step_id (recommended for operator logs)."""

    def format(self, record: logging.LogRecord) -> str:
        ts = datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat().replace("+00:00", "Z")
        payload: dict[str, Any] = {
            "ts": ts,
            "level": record.levelname,
            "logger": record.name,
            "msg": redact_message(record.getMessage()),
            "request_id": request_id_var.get(),
            "run_id": run_id_var.get(),
            "step_id": step_id_var.get(),
            "discovery_run_id": discovery_run_id_var.get(),
        }
        if record.pathname:
            payload["source"] = f"{record.pathname}:{record.lineno}"
        if record.exc_info:
            payload["exc_info"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str, ensure_ascii=False)


class RuntimePlainFormatter(logging.Formatter):
    """Text lines with correlation + step_id."""

    def format(self, record: logging.LogRecord) -> str:
        record.request_id = request_id_var.get() or "-"
        record.run_id = run_id_var.get() or "-"
        record.step_id = step_id_var.get() or "-"
        record.discovery_run_id = discovery_run_id_var.get() or "-"
        return super().format(record)


def ensure_runtime_observability() -> None:
    """Idempotent: attach stderr handler to runtime/browser loggers (see MILESTONE_5)."""
    global _runtime_obs_configured
    if _runtime_obs_configured:
        return
    _runtime_obs_configured = True
    settings = get_settings()
    level = getattr(logging, settings.log_level.upper(), logging.INFO)
    fmt = settings.log_format.strip().lower()
    for name in ("backend.runtime", "backend.browser"):
        log = logging.getLogger(name)
        log.handlers.clear()
        log.setLevel(level)
        log.propagate = False
        h = logging.StreamHandler(sys.stderr)
        h.setLevel(level)
        h.addFilter(SecretRedactingFilter())
        if fmt == "json":
            h.setFormatter(RuntimeJsonFormatter())
        else:
            line_fmt = (
                "%(asctime)s %(levelname)s "
                "[request_id=%(request_id)s run_id=%(run_id)s step_id=%(step_id)s discovery_run_id=%(discovery_run_id)s] "
                "%(name)s: %(message)s"
            )
            h.setFormatter(RuntimePlainFormatter(line_fmt))
        log.addHandler(h)


@contextmanager
def runtime_step_scope(step_id: str | None) -> Iterator[None]:
    tok: Token[str | None] | None = None
    if step_id is not None:
        tok = step_id_var.set(step_id)
    try:
        yield
    finally:
        if tok is not None:
            step_id_var.reset(tok)
