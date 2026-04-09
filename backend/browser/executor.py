"""One validated action per call (RUNTIME_CONTRACTS ApplicationAction, ActionType)."""

from __future__ import annotations

import re
import time
from pathlib import Path
from typing import Any

from playwright.sync_api import Page, TimeoutError as PlaywrightTimeout

from backend.browser.observer import observe_page


class ActionExecutionError(Exception):
    def __init__(self, code: str, message: str, *, retryable: bool = True) -> None:
        super().__init__(message)
        self.code = code
        self.retryable = retryable


def execute_action(
    page: Page,
    *,
    run_id: str,
    page_id: str,
    action: dict[str, Any],
    observed: dict[str, Any],
) -> dict[str, Any]:
    """Returns result dict with outcome, duration_ms, new observation optional."""
    t0 = time.perf_counter()
    at = action["action_type"]
    target = str(action.get("target_ref") or "")
    val = action.get("input_value")

    if at == "goto_url":
        url = str(val or target)
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=60_000)
        except PlaywrightTimeout as e:
            raise ActionExecutionError("NAVIGATION_TIMEOUT", str(e), retryable=True) from e
        except Exception as e:
            raise ActionExecutionError("NAVIGATION_TARGET_NOT_FOUND", str(e), retryable=True) from e
        obs = observe_page(page, run_id=run_id, page_id=page_id)
        return _ok(t0, obs)

    if at == "wait_for":
        ms = int(val or 1000)
        page.wait_for_timeout(min(ms, 60_000))
        obs = observe_page(page, run_id=run_id, page_id=page_id)
        return _ok(t0, obs)

    if at == "type_text":
        field_id = _parse_field_target(target)
        field = _find_field(observed, field_id)
        if not field:
            raise ActionExecutionError(
                "NAVIGATION_STALE_PAGE_CONTEXT",
                "target field not on observed page",
                retryable=False,
            )
        loc = _locate_field(page, field)
        loc.click(timeout=10_000)
        loc.fill("")
        loc.fill(str(val or ""), timeout=10_000)
        obs = observe_page(page, run_id=run_id, page_id=page_id)
        return _ok(t0, obs)

    if at == "select_option":
        field_id = _parse_field_target(target)
        field = _find_field(observed, field_id)
        if not field:
            raise ActionExecutionError("NAVIGATION_STALE_PAGE_CONTEXT", "unknown field", retryable=False)
        loc = _locate_field(page, field)
        sval = str(val or "")
        try:
            loc.select_option(label=sval)
        except Exception:
            loc.select_option(value=sval)
        obs = observe_page(page, run_id=run_id, page_id=page_id)
        return _ok(t0, obs)

    if at == "set_checkbox":
        field_id = _parse_field_target(target)
        field = _find_field(observed, field_id)
        if not field:
            raise ActionExecutionError("NAVIGATION_STALE_PAGE_CONTEXT", "unknown field", retryable=False)
        loc = _locate_field(page, field)
        checked = bool(val)
        if checked:
            loc.check()
        else:
            loc.uncheck()
        obs = observe_page(page, run_id=run_id, page_id=page_id)
        return _ok(t0, obs)

    if at == "upload_file":
        field_id = _parse_field_target(target)
        field = _find_field(observed, field_id)
        if not field:
            raise ActionExecutionError("NAVIGATION_STALE_PAGE_CONTEXT", "unknown field", retryable=False)
        path = Path(str(val or ""))
        if not path.is_file():
            raise ActionExecutionError("VALIDATION_INVALID_FORMAT", "upload path missing", retryable=False)
        loc = _locate_field(page, field)
        loc.set_input_files(str(path))
        obs = observe_page(page, run_id=run_id, page_id=page_id)
        return _ok(t0, obs)

    if at == "click":
        if target.startswith("submit:") or target == "submit:default":
            bl = page.locator("button[type='submit'], input[type='submit']")
            if bl.count() > 0:
                bl.first.click(timeout=15_000)
            else:
                page.get_by_role("button", name=re.compile(r"submit|apply", re.I)).first.click(timeout=15_000)
        else:
            raise ActionExecutionError("NAVIGATION_TARGET_NOT_FOUND", "unsupported click target", retryable=False)
        obs = observe_page(page, run_id=run_id, page_id=page_id)
        return _ok(t0, obs)

    if at == "submit_form":
        btn = page.locator("button[type='submit'], input[type='submit']").first
        if btn.count() == 0:
            btn = page.get_by_role("button", name=re.compile(r"submit|apply|send", re.I)).first
        btn.click(timeout=15_000)
        obs = observe_page(page, run_id=run_id, page_id=page_id)
        return _ok(t0, obs)

    raise ActionExecutionError("VALIDATION_INVALID_ENUM", f"unsupported action {at}", retryable=False)


def _ok(t0: float, obs: dict[str, Any]) -> dict[str, Any]:
    return {
        "outcome": "succeeded",
        "duration_ms": int((time.perf_counter() - t0) * 1000),
        "new_observation": obs,
    }


def _parse_field_target(target: str) -> str:
    if target.startswith("field:"):
        return target.split("field:", 1)[1]
    return target


def _find_field(observed: dict[str, Any], field_id: str) -> dict[str, Any] | None:
    for f in observed.get("form_fields") or []:
        if f.get("field_id") == field_id:
            return f
    return None


def _locate_field(page: Page, field: dict[str, Any]):
    hint = field.get("locator_hint") or {}
    el_id = hint.get("id") or ""
    name = hint.get("name") or ""
    label = field.get("label") or ""
    if el_id:
        return page.locator(f"#{_escape_css_id(el_id)}").first
    if name:
        return page.locator(f"[name='{_escape_attr(name)}']").first
    if label:
        return page.get_by_label(label, exact=False).first
    raise ActionExecutionError("NAVIGATION_TARGET_NOT_FOUND", "cannot resolve field", retryable=False)


def _escape_css_id(s: str) -> str:
    return re.sub(r"([.:+\[\]])", r"\\\1", s)


def _escape_attr(s: str) -> str:
    return s.replace("'", "\\'")


