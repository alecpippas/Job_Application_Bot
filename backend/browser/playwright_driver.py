"""Playwright lifecycle wrapper for sync API usage from the worker thread."""

from __future__ import annotations

from pathlib import Path

from playwright.sync_api import Browser, BrowserContext, Page, Playwright, sync_playwright


class PlaywrightDriver:
    """Optional Playwright trace zip (EVENT_SCHEMAS artifact_created artifact_type=trace)."""

    def __init__(
        self,
        *,
        headless: bool = True,
        trace_zip_path: Path | None = None,
    ) -> None:
        self._headless = headless
        self._trace_zip_path = trace_zip_path
        self._tracing_started = False
        self._p: Playwright | None = None
        self._browser: Browser | None = None
        self._context: BrowserContext | None = None

    def start(self) -> None:
        self._p = sync_playwright().start()
        assert self._p is not None
        self._browser = self._p.chromium.launch(headless=self._headless)
        self._context = self._browser.new_context(accept_downloads=True)
        if self._trace_zip_path is not None:
            self._context.tracing.start(screenshots=True, snapshots=True, sources=True)
            self._tracing_started = True

    def new_page(self) -> Page:
        if self._context is None:
            raise RuntimeError("PlaywrightDriver not started")
        return self._context.new_page()

    def stop(self) -> bytes | None:
        """Close browser; if tracing was started, return trace zip bytes (caller persists)."""
        trace_bytes: bytes | None = None
        if self._context is not None and self._tracing_started and self._trace_zip_path is not None:
            try:
                self._context.tracing.stop(path=str(self._trace_zip_path))
            except Exception:
                pass
            p = self._trace_zip_path
            if p.is_file():
                try:
                    trace_bytes = p.read_bytes()
                except OSError:
                    trace_bytes = None
                try:
                    p.unlink(missing_ok=True)
                except OSError:
                    pass
            self._tracing_started = False
        if self._context:
            self._context.close()
            self._context = None
        if self._browser:
            self._browser.close()
            self._browser = None
        if self._p:
            self._p.stop()
            self._p = None
        return trace_bytes
