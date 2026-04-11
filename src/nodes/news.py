"""
Node 3 — News & Risk (SearxNG + LLM)
Fetches recent news for each surviving ticker and the macro context.
Vetoes trades where a risk flag is found (SEBI, earnings, promoter selling).
"""
from __future__ import annotations

import json
import logging

from src.state import AgentState
from src.tools.search import search_news
from src.tools.llm import chat_json
from src.tools.events import emit

logger = logging.getLogger(__name__)

_SYSTEM = """You are a financial risk analyst specialising in Indian equities.
You receive recent news headlines for a stock and must assess:
1. Overall sentiment
2. Whether there is a risk flag that should veto the trade

Respond ONLY with valid JSON:
{
  "sentiment": "bullish" | "neutral" | "bearish",
  "risk_flag": "<brief description of risk>" | null,
  "summary": "<1-2 sentence news summary>"
}

Risk flags that MUST be set (non-null):
- SEBI investigation or regulatory action
- Earnings announcement within the next 2 days
- Promoter selling or pledging shares
- Major corporate fraud or scandal
- RBI action negatively targeting the company's sector
"""

# Company name map for cleaner search queries (expanded at runtime from ticker)
def _company_name(ticker: str) -> str:
    """Strip .NS / .BO suffix for a cleaner search query."""
    return ticker.replace(".NS", "").replace(".BO", "").replace("-", " ")


async def news_node(state: AgentState) -> dict:
    await emit(state, {"type": "node_start", "node": "news"})

    analyses = dict(state.get("analyses", {}))
    surviving: list[str] = []
    errors: list[str] = list(state.get("errors", []))

    # Fetch macro context once per run (cached in this coroutine scope)
    macro_news = await search_news("Nifty 50 FII DII India stock market today", max_results=3)
    macro_text = "\n".join(
        f"- {r['title']}: {r['snippet']}" for r in macro_news
    ) or "No macro news found."

    for ticker in state["shortlisted"]:
        await emit(state, {"type": "ticker_progress", "ticker": ticker, "phase": "news"})

        company = _company_name(ticker)
        headlines = await search_news(f"{company} NSE stock news India", max_results=5)
        headlines_text = "\n".join(
            f"- {r['title']}: {r['snippet']}" for r in headlines
        ) or "No recent news found."

        user_prompt = (
            f"Stock: {ticker} ({company})\n\n"
            f"Recent company news:\n{headlines_text}\n\n"
            f"Macro context:\n{macro_text}"
        )

        try:
            result = await chat_json(system=_SYSTEM, user=user_prompt)
        except Exception as exc:
            logger.error("News LLM failed for %s: %s", ticker, exc)
            errors.append(f"{ticker}: news LLM error — {exc}")
            # On LLM failure, be conservative: keep the ticker but mark neutral
            analyses[ticker]["news_sentiment"] = "neutral"
            analyses[ticker]["risk_flag"] = None
            analyses[ticker]["news_summary"] = "News analysis unavailable."
            surviving.append(ticker)
            continue

        sentiment = str(result.get("sentiment", "neutral"))
        risk_flag = result.get("risk_flag") or None
        summary = str(result.get("summary", ""))

        analyses[ticker]["news_sentiment"] = sentiment
        analyses[ticker]["risk_flag"] = risk_flag
        analyses[ticker]["news_summary"] = summary

        if risk_flag:
            # Veto — mark confidence=0 so probability node skips
            analyses[ticker]["confidence"] = 0
            analyses[ticker]["reasoning"] = (
                f"Vetoed: {risk_flag}. {analyses[ticker].get('reasoning', '')}"
            )
            await emit(state, {
                "type": "ticker_vetoed",
                "ticker": ticker,
                "risk_flag": risk_flag,
            })
            logger.info("%s vetoed: %s", ticker, risk_flag)
        else:
            surviving.append(ticker)

    return {
        "shortlisted": surviving,
        "analyses": analyses,
        "errors": errors,
    }
