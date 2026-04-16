"""Structured logging and secret redaction (M5, LOCAL_CONFIG_FORMATS.md)."""

from __future__ import annotations

import json
import logging
import re
import sys
from datetime import datetime, timezone
from typing import Any

from backend.core.correlation import discovery_run_id_var, request_id_var, run_id_var


# Patterns that may appear in log messages when debugging; strip to operator-safe output.
_REDACT_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"(?i)(password|passwd|pwd|secret|api_key|apikey|token)\s*[:=]\s*\S+"), r"\1=<redacted>"),
    (re.compile(r"(?i)bearer\s+\S+"), "bearer <redacted>"),
    (re.compile(r"(?i)(authorization)\s*[:=]\s*\S+"), r"\1=<redacted>"),
    (re.compile(r"\bsk-[a-zA-Z0-9]{10,}\b"), "sk-<redacted>"),
)


def redact_message(text: str) -> str:
    out = text
    for rx, repl in _REDACT_PATTERNS:
        out = rx.sub(repl, out)
    return out


class SecretRedactingFilter(logging.Filter):
    """Filter that redacts likely secrets from log record text (best-effort)."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = redact_message(record.msg)
        if record.args:
            if isinstance(record.args, dict):
                record.args = {k: redact_message(str(v)) if isinstance(v, str) else v for k, v in record.args.items()}
            elif isinstance(record.args, tuple):
                record.args = tuple(
                    redact_message(str(a)) if isinstance(a, str) else a for a in record.args
                )
        return True


class JsonLogFormatter(logging.Formatter):
    """One JSON object per line; includes correlation IDs from contextvars."""

    def format(self, record: logging.LogRecord) -> str:
        ts = datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat().replace("+00:00", "Z")
        payload: dict[str, Any] = {
            "ts": ts,
            "level": record.levelname,
            "logger": record.name,
            "msg": redact_message(record.getMessage()),
            "request_id": request_id_var.get(),
            "run_id": run_id_var.get(),
            "discovery_run_id": discovery_run_id_var.get(),
        }
        if record.pathname:
            payload["source"] = f"{record.pathname}:{record.lineno}"
        if record.exc_info:
            payload["exc_info"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str, ensure_ascii=False)


def configure_logging(*, log_format: str, log_level: str) -> None:
    """Attach structured handlers to the `backend` package logger (M5).

    Keeps uvicorn/root logging separate so operator-facing backend logs are consistent.
    """
    level = getattr(logging, log_level.upper(), logging.INFO)
    backend_log = logging.getLogger("backend")
    backend_log.handlers.clear()
    backend_log.setLevel(level)
    backend_log.propagate = False

    handler = logging.StreamHandler(sys.stderr)
    handler.setLevel(level)
    handler.addFilter(SecretRedactingFilter())
    if log_format.strip().lower() == "json":
        handler.setFormatter(JsonLogFormatter())
    else:
        fmt = (
            "%(asctime)s %(levelname)s "
            "[request_id=%(request_id)s run_id=%(run_id)s discovery_run_id=%(discovery_run_id)s] "
            "%(name)s: %(message)s"
        )

        class ContextPlainFormatter(logging.Formatter):
            def format(self, record: logging.LogRecord) -> str:
                record.request_id = request_id_var.get() or "-"
                record.run_id = run_id_var.get() or "-"
                record.discovery_run_id = discovery_run_id_var.get() or "-"
                return super().format(record)

        handler.setFormatter(ContextPlainFormatter(fmt))

    backend_log.addHandler(handler)
