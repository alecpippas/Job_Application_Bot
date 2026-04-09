"""Resolve careers URLs and ATS vendor params from intent targets (M2.1)."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import httpx

from backend.discovery.intent_schema import DiscoveryIntent, TargetCompany
from backend.discovery.search_serp import serpapi_search

logger = logging.getLogger(__name__)

USER_AGENT = "JobApplicationBot/0.1 (+https://example.local)"


@dataclass
class BoardResolution:
    vendor: str
    connector_params_json: dict[str, Any]
    careers_url: str | None
    source_url: str | None
    confidence: float


def domain_allowed(host: str, intent: DiscoveryIntent) -> bool:
    h = host.lower().lstrip(".")
    deny = {d.strip().lower().lstrip(".") for d in intent.deny_domains if d.strip()}
    allow = {d.strip().lower().lstrip(".") for d in intent.allow_domains if d.strip()}
    if deny and any(h == d or h.endswith("." + d) for d in deny):
        return False
    if allow:
        return any(h == a or h.endswith("." + a) for a in allow)
    return True


def robots_allows_fetch(url: str, timeout_s: float = 10.0) -> bool:
    try:
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            return False
        base = f"{parsed.scheme}://{parsed.netloc}"
        robots_url = f"{base}/robots.txt"
        rp = RobotFileParser()
        rp.set_url(robots_url)
        with httpx.Client(timeout=timeout_s, follow_redirects=True) as client:
            r = client.get(robots_url)
            if r.status_code >= 400:
                return True
            rp.parse(r.text.splitlines())
        return rp.can_fetch(USER_AGENT, url)
    except Exception as e:
        logger.debug("robots check failed for %s: %s", url, e)
        return True


def _normalize_domain(s: str) -> str:
    s = s.strip().lower()
    s = re.sub(r"^https?://", "", s)
    s = s.split("/")[0]
    return s.rstrip(".")


def _guess_careers_paths() -> list[str]:
    return [
        "/careers",
        "/jobs",
        "/about/careers",
        "/company/careers",
        "/open-positions",
        "/careers/jobs",
    ]


def _fetch_text(url: str, timeout_s: float = 15.0) -> str | None:
    try:
        with httpx.Client(timeout=timeout_s, headers={"User-Agent": USER_AGENT}) as client:
            r = client.get(url, follow_redirects=True)
            if r.status_code >= 400:
                return None
            return r.text[:500_000]
    except Exception:
        return None


def _extract_ats_from_html(html: str, page_url: str) -> BoardResolution | None:
    """Detect Greenhouse, Ashby, Lever job boards from page HTML."""
    m = re.search(
        r"boards\.greenhouse\.io/([a-zA-Z0-9_-]+)",
        html,
        re.I,
    )
    if m:
        slug = m.group(1)
        return BoardResolution(
            vendor="greenhouse",
            connector_params_json={"board_token": slug},
            careers_url=page_url,
            source_url=page_url,
            confidence=0.9,
        )
    m = re.search(r"job_boards\.greenhouse\.io/([a-zA-Z0-9_-]+)", html, re.I)
    if m:
        slug = m.group(1)
        return BoardResolution(
            vendor="greenhouse",
            connector_params_json={"board_token": slug},
            careers_url=page_url,
            source_url=page_url,
            confidence=0.85,
        )
    m = re.search(r"jobs\.ashbyhq\.com/([a-zA-Z0-9_-]+)", html, re.I)
    if m:
        org = m.group(1)
        return BoardResolution(
            vendor="ashby",
            connector_params_json={"org_slug": org},
            careers_url=page_url,
            source_url=page_url,
            confidence=0.9,
        )
    m = re.search(r"jobs\.lever\.co/([a-zA-Z0-9_-]+)", html, re.I)
    if m:
        site = m.group(1)
        return BoardResolution(
            vendor="lever",
            connector_params_json={"company_slug": site},
            careers_url=page_url,
            source_url=page_url,
            confidence=0.9,
        )
    return None


def expand_targets_for_intent(
    intent: DiscoveryIntent,
    *,
    serpapi_key: str | None,
) -> tuple[list[TargetCompany], str | None]:
    """
    Build target company rows from intent (explicit list or keyword search).
    Returns (targets, error_code).
    """
    if intent.target_companies:
        return list(intent.target_companies)[: intent.max_companies], None
    if not intent.keywords:
        return [], None
    if intent.resolution_strategy == "static_seeds_only":
        return [], "DISCOVERY_TARGET_RESOLUTION_FAILED"
    if not serpapi_key:
        return [], "DISCOVERY_SEARCH_FAILED"
    q = " ".join(intent.keywords)
    if intent.locations:
        q += " " + " ".join(intent.locations)
    q += " careers jobs"
    results = serpapi_search(serpapi_key, q, num=min(20, intent.max_companies * 3))
    if not results:
        return [], "DISCOVERY_SEARCH_FAILED"
    seen: set[str] = set()
    out: list[TargetCompany] = []
    for r in results:
        link = r.get("link")
        if not link or not isinstance(link, str):
            continue
        host = urlparse(link).netloc.lower()
        if not host or host in seen:
            continue
        if not domain_allowed(host, intent):
            continue
        seen.add(host)
        title = r.get("title")
        name = title.strip() if isinstance(title, str) and title.strip() else host
        out.append(TargetCompany(name=name, domain=host, careers_url_hint=None))
        if len(out) >= intent.max_companies:
            break
    if not out:
        return [], "DISCOVERY_SEARCH_FAILED"
    return out, None


def resolve_target_to_boards(
    target: TargetCompany,
    intent: DiscoveryIntent,
    *,
    serpapi_key: str | None,
    allow_generic_fallback: bool,
) -> tuple[list[BoardResolution], str | None]:
    """
    Returns (boards, error_code).
    error_code: ROBOTS_DISALLOWED, RESOLUTION_FAILED, DISCOVERY_ATS_UNRESOLVED, etc.
    """
    careers_url: str | None = None
    if target.careers_url_hint:
        careers_url = target.careers_url_hint.strip()
    domain = _normalize_domain(target.domain) if target.domain else None

    use_search = intent.resolution_strategy in ("hybrid", "search_only") and serpapi_key

    if not careers_url and domain:
        for path in _guess_careers_paths():
            candidate = f"https://{domain}{path}"
            if not robots_allows_fetch(candidate):
                continue
            text = _fetch_text(candidate)
            if text:
                careers_url = candidate
                break

    if not careers_url and domain and use_search:
        q = f"site:{domain} careers jobs"
        if target.name:
            q = f"{target.name} careers jobs {domain}"
        results = serpapi_search(serpapi_key, q, num=5)
        for r in results:
            link = r.get("link")
            if not link or not isinstance(link, str):
                continue
            p = urlparse(link)
            if not domain_allowed(p.netloc, intent):
                continue
            if not robots_allows_fetch(link):
                return [], "DISCOVERY_ROBOTS_DENIED"
            text = _fetch_text(link)
            if text:
                careers_url = link
                break

    if not careers_url and target.name and use_search and not domain:
        q = f"{target.name} careers jobs official"
        results = serpapi_search(serpapi_key, q, num=8)
        for r in results:
            link = r.get("link")
            if not link or not isinstance(link, str):
                continue
            p = urlparse(link)
            if not domain_allowed(p.netloc, intent):
                continue
            if not robots_allows_fetch(link):
                return [], "DISCOVERY_ROBOTS_DENIED"
            text = _fetch_text(link)
            if text:
                careers_url = link
                break

    if not careers_url:
        return [], "DISCOVERY_TARGET_RESOLUTION_FAILED"

    if not robots_allows_fetch(careers_url):
        return [], "DISCOVERY_ROBOTS_DENIED"

    html = _fetch_text(careers_url)
    if not html:
        return [], "DISCOVERY_TARGET_RESOLUTION_FAILED"

    board = _extract_ats_from_html(html, careers_url)
    if board:
        p = urlparse(careers_url)
        if not domain_allowed(p.netloc, intent):
            return [], "DISCOVERY_TARGET_RESOLUTION_FAILED"
        return [board], None

    if allow_generic_fallback:
        p = urlparse(careers_url)
        if domain_allowed(p.netloc, intent):
            return [
                BoardResolution(
                    vendor="generic",
                    connector_params_json={"careers_url": careers_url},
                    careers_url=careers_url,
                    source_url=careers_url,
                    confidence=0.4,
                )
            ], None

    return [], "DISCOVERY_ATS_UNRESOLVED"
