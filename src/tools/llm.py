"""
OpenRouter LLM client.
Always uses JSON-mode responses to eliminate hallucinated structure.
Never pass raw OHLCV data — only pre-computed numeric features.
"""
from __future__ import annotations

import asyncio
import json
import logging

import httpx

from src.config import settings

logger = logging.getLogger(__name__)

_TIMEOUT = httpx.Timeout(60.0, connect=10.0)
_MAX_RETRIES = 2


async def chat_json(system: str, user: str) -> dict:
    """
    Call OpenRouter with JSON-mode enabled.
    Returns parsed dict. Raises RuntimeError on repeated failure.
    """
    payload = {
        "model": settings.openrouter_model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "response_format": {"type": "json_object"},
        "temperature": 0.1,
    }
    headers = {
        "Authorization": f"Bearer {settings.openrouter_api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://github.com/stock-analyst-agent",
        "X-Title": "Stock Analyst Agent",
    }

    for attempt in range(_MAX_RETRIES + 1):
        try:
            async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
                resp = await client.post(
                    f"{settings.openrouter_base_url}/chat/completions",
                    json=payload,
                    headers=headers,
                )
                if resp.status_code in (429, 500, 502, 503, 504):
                    wait = 2 ** attempt
                    logger.warning("OpenRouter %s, retry %d in %ds", resp.status_code, attempt, wait)
                    await asyncio.sleep(wait)
                    continue
                resp.raise_for_status()
                content = resp.json()["choices"][0]["message"]["content"]
                return json.loads(content)
        except (httpx.HTTPError, json.JSONDecodeError, KeyError) as exc:
            if attempt == _MAX_RETRIES:
                raise RuntimeError(f"LLM call failed after {_MAX_RETRIES + 1} attempts: {exc}") from exc
            await asyncio.sleep(2 ** attempt)

    raise RuntimeError("LLM call exhausted retries")
