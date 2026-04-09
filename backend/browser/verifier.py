"""Postcondition checks for sensitive steps (submit) — APPLICATION_STATE_MACHINE submitted entry rules."""

from __future__ import annotations

import re
from typing import Any

from playwright.sync_api import Page


def verify_submission(
    page: Page,
    *,
    expected: dict[str, Any],
) -> tuple[bool, str, dict[str, Any]]:
    """
    Returns (ok, confirmation_value, evidence dict).
    Contract: submission is verified, not merely clicked (RUNTIME_CONTRACTS / state machine).
    """
    url = page.url
    title = ""
    try:
        title = page.title()
    except Exception:
        pass
    body_text = ""
    try:
        body_text = page.inner_text("body")[:8000]
    except Exception:
        pass

    # Demo fixture: data-demo-success attribute
    try:
        demo = page.locator("[data-demo-success='true']")
        if demo.count() > 0 and demo.first.is_visible():
            return True, "demo_success_marker", {"url": url, "title": title}
    except Exception:
        pass

    patterns = [
        r"application\s+submitted",
        r"thank\s+you\s+for\s+applying",
        r"submission\s+confirmed",
        r"successfully\s+submitted",
    ]
    low = body_text.lower()
    for p in patterns:
        if re.search(p, low):
            return True, p, {"url": url, "snippet": body_text[:500]}

    # URL-based confirmation (ATS often redirects)
    if re.search(r"success|confirm|complete|thanks|submitted", url, re.I):
        return True, url, {"url": url}

    if expected.get("type") == "url_contains":
        needle = str(expected.get("value", ""))
        if needle and needle in url:
            return True, needle, {"url": url}

    return False, "", {"url": url, "title": title, "body_preview": body_text[:400]}
