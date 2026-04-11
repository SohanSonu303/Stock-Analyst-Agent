"""
SearxNG news search client.
Assumes a local SearxNG instance at settings.searxng_url.
"""
from __future__ import annotations

import logging

import httpx

from src.config import settings

logger = logging.getLogger(__name__)

_TIMEOUT = httpx.Timeout(15.0, connect=5.0)


async def search_news(query: str, max_results: int = 5) -> list[dict]:
    """
    Search SearxNG for news headlines.
    Returns list of {title, snippet, url} dicts (may be empty on failure).
    """
    params = {
        "q": query,
        "format": "json",
        "categories": "news",
        "time_range": "week",
        "language": "en",
    }
    try:
        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            resp = await client.get(f"{settings.searxng_url}/search", params=params)
            resp.raise_for_status()
            data = resp.json()
            results = data.get("results", [])[:max_results]
            return [
                {
                    "title": r.get("title", ""),
                    "snippet": r.get("content", ""),
                    "url": r.get("url", ""),
                }
                for r in results
            ]
    except httpx.HTTPError as exc:
        logger.warning("SearxNG search failed for %r: %s", query, exc)
        return []
