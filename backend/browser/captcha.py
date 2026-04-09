"""CAPTCHA detection hooks (RUNTIME_CONTRACTS CaptchaChallenge, EVENT_SCHEMAS captcha_*)."""

# a hook is a function that is called by the runtime to detect a captcha

from __future__ import annotations

import hashlib
from dataclasses import dataclass

from playwright.sync_api import Page


@dataclass
class CaptchaDetection:
    challenge_id: str
    challenge_type: str
    requires_manual: bool
    confidence: float


def detect_captcha(page: Page, *, run_id: str) -> CaptchaDetection | None:
    """Heuristic DOM/iframe detection; returns None if no captcha signals."""
    try:
        html = page.content()
    except Exception:
        return None
    lower = html.lower()
    if "recaptcha" in lower or "g-recaptcha" in lower:
        return CaptchaDetection(
            challenge_id=_cid(run_id, "recaptcha"),
            challenge_type="recaptcha",
            requires_manual=True,
            confidence=0.9,
        )
    if "hcaptcha" in lower or "h-captcha" in lower:
        return CaptchaDetection(
            challenge_id=_cid(run_id, "hcaptcha"),
            challenge_type="hcaptcha",
            requires_manual=True,
            confidence=0.9,
        )
    frames = page.frames # page.frames is a list of Frame objects, each Frame object has a url attribute like: "https://www.google.com/recaptcha/api2/anchor?ar=1&k=6Lc689QrAAAAAMnXQyQz29gC-zRZkD9Rf-K28XNc&co=aHR0cHM6Ly93d3cuZ29vZ2xlLmNvbTo0NDM.&hl=en&v=cZ1nN01Ou7rTd-_WtM5G5w&size=normal&cb=25k2s68w9574"
    for fr in frames:
        u = (fr.url or "").lower() # returns the url of the frame or "" if no url ("" is truthy in python compared to None which is returned by fr.url if no url)
        if "recaptcha" in u or "hcaptcha" in u:
            return CaptchaDetection(
                challenge_id=_cid(run_id, "iframe"),
                challenge_type="unknown",
                requires_manual=True,
                confidence=0.85,
            )
    return None


def _cid(run_id: str, kind: str) -> str:
    """Generate a unique challenge ID for a given run and kind."""
    raw = f"{run_id}:{kind}".encode() # encode() converts the string to bytes
    return f"captcha_{hashlib.sha256(raw).hexdigest()[:24]}"
    # hashlib.sha256(raw).hexdigest() returns the sha256 hash of the raw bytes as a hex string
    # [:24] takes the first 24 characters of the hex string
    # f"captcha_{...}" returns the string "captcha_" followed by the hex string
    # this is a unique challenge ID for a given run and kind
