"""Optional SerpAPI search for careers URL discovery."""

from __future__ import annotations

import logging
from typing import Any

import httpx

logger = logging.getLogger(__name__)


def serpapi_search(
    api_key: str,
    query: str,
    *,
    num: int = 5,
    timeout_s: float = 30.0,
) -> list[dict[str, Any]]:
    """Return organic results from SerpAPI Google search."""
    url = "https://serpapi.com/search.json"
    params = {"engine": "google", "q": query, "api_key": api_key, "num": num}
    try:
        with httpx.Client(timeout=timeout_s) as client:
            r = client.get(url, params=params)
            r.raise_for_status()
            data = r.json()
    except Exception as e:
        logger.warning("SerpAPI request failed: %s", e)
        return []
    organic = data.get("organic_results") or []
    out: list[dict[str, Any]] = []
    for item in organic[:num]:
        link = item.get("link")
        title = item.get("title")
        if link:
            out.append({"link": str(link), "title": str(title) if title else None})
    return out
