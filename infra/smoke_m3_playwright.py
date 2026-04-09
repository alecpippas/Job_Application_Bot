#!/usr/bin/env python3
"""
Minimal Playwright smoke check (Milestone 3 / Infra QA).

Use the same steps as CI (see infra/PLAYWRIGHT_CI.md):
  pip install -e ".[dev]"   # or pip install -e .
  playwright install --with-deps chromium   # Linux CI
  playwright install chromium                 # Windows/macOS often sufficient locally

Exit 0 if Chromium launches and loads about:blank; non-zero on failure.
"""
from __future__ import annotations

import sys


def main() -> int:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as e:
        print("playwright package not installed:", e, file=sys.stderr)
        return 1

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            try:
                page = browser.new_page()
                page.goto("about:blank")
                if page.evaluate("() => document.readyState") != "complete":
                    print("unexpected readyState", file=sys.stderr)
                    return 1
            finally:
                browser.close()
    except Exception as e:
        print("Playwright smoke failed:", e, file=sys.stderr)
        return 1

    print("Playwright Chromium smoke OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
