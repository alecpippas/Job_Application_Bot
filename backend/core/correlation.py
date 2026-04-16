"""Request/run correlation IDs for structured logging (M5).

Field names align with API envelope meta.request_id and resource id conventions
(API_CONTRACTS.md, LOCAL_CONFIG_FORMATS.md redaction expectations).
"""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar, Token
from typing import Iterator

request_id_var: ContextVar[str | None] = ContextVar("request_id", default=None)
run_id_var: ContextVar[str | None] = ContextVar("run_id", default=None)
discovery_run_id_var: ContextVar[str | None] = ContextVar("discovery_run_id", default=None)


@contextmanager
def correlation_scope(
    *,
    request_id: str | None = None,
    run_id: str | None = None,
    discovery_run_id: str | None = None,
) -> Iterator[None]:
    """Bind correlation IDs for the current async task / call stack."""
    tokens: list[tuple[ContextVar[str | None], Token[str | None]]] = []
    if request_id is not None:
        tokens.append((request_id_var, request_id_var.set(request_id)))
    if run_id is not None:
        tokens.append((run_id_var, run_id_var.set(run_id)))
    if discovery_run_id is not None:
        tokens.append((discovery_run_id_var, discovery_run_id_var.set(discovery_run_id)))
    try:
        yield
    finally:
        for var, tok in reversed(tokens):
            var.reset(tok)
