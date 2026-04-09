"""Playwright lifecycle wrapper for sync API usage from the worker thread."""

from __future__ import annotations

from playwright.sync_api import Browser, BrowserContext, Page, Playwright, sync_playwright


class PlaywrightDriver:
    def __init__(self, *, headless: bool = True) -> None:
        self._headless = headless
        self._p: Playwright | None = None
        self._browser: Browser | None = None
        self._context: BrowserContext | None = None

    def start(self) -> None:
        self._p = sync_playwright().start()
        assert self._p is not None
        self._browser = self._p.chromium.launch(headless=self._headless)
        self._context = self._browser.new_context(accept_downloads=True)

    def new_page(self) -> Page:
        if self._context is None:
            raise RuntimeError("PlaywrightDriver not started")
        return self._context.new_page()

    def stop(self) -> None:
        if self._context:
            self._context.close()
            self._context = None
        if self._browser:
            self._browser.close()
            self._browser = None
        if self._p:
            self._p.stop()
            self._p = None
