# Stock-Analyst-Agent — Claude Instructions

## Project Purpose
LangGraph multi-agent system that scans the Indian stock market (NSE/BSE) daily, identifies high-probability swing-trade setups, and produces a structured trade-plan report with entry/SL/target and a confluence-based probability score.

For user-facing documentation (strategies, output format, daily workflow) — see [README.md](README.md).

---

## Critical Architectural Rule (NEVER VIOLATE)
**Python does ALL math. The LLM does ONLY reasoning.**

- Indicators (EMA, SMA, RSI, ATR, volume averages, Fibonacci levels, R:R ratios) are computed in Python via `pandas-ta` — never by the LLM.
- Every LLM prompt must receive pre-computed numeric features in the message body — never raw OHLCV arrays.
- The LLM's jobs: grade setup quality, read news, write reasoning narratives, and synthesize confluence into a human paragraph.

---

## Stack (locked — do not change without user approval)

| Layer | Library / Service |
|---|---|
| Orchestration | `langgraph` + `langchain-core` |
| Data | `yfinance` (`.NS` / `.BO` suffixes for NSE/BSE) |
| Indicators | `pandas-ta` (pure Python — no TA-Lib/C toolchain) |
| LLM | OpenRouter API → `deepseek/deepseek-v3.2` via `httpx` |
| News/Search | Local SearxNG at `http://localhost:8080` |
| Backend | `fastapi` + `uvicorn` + `sse-starlette` |
| Frontend | Vanilla HTML/CSS/JS (no framework, no build step) |

---

## Environment Variables

```
OPENROUTER_API_KEY=<your key>
OPENROUTER_MODEL=deepseek/deepseek-v3.2
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
SEARXNG_URL=http://localhost:8080
CACHE_DIR=data/cache
```

Copy `.env.example` to `.env` and set `OPENROUTER_API_KEY` before running.

---

## Run Commands

### Local development (uv, no Docker)
```bash
# Install all dependencies (including dev group)
uv sync

# Start web server (primary runtime)
uv run uvicorn src.server:app --reload --port 8000
# Then open http://localhost:8000

# CLI one-shot (debug/dry-run)
uv run python -m src.main --universe nifty50
uv run python -m src.main --universe nifty500
uv run python -m src.main --ticker RELIANCE.NS
uv run python -m src.main --ticker RELIANCE.NS --dry-run   # no LLM/SearxNG

# Tests
uv run pytest tests/
```

### Docker — macOS local dev (`docker-compose.yml`)
Runs SearXNG + the agent web UI together. UI is on port 5001.
```bash
cp .env.example .env          # then set OPENROUTER_API_KEY inside .env
docker compose up --build -d  # build image + start all services (first time or after code changes)
docker compose up -d          # start without rebuilding (faster, when image is already built)
docker compose logs -f        # stream logs from all services
docker compose logs -f agent-web   # stream agent logs only

# Open http://localhost:5001
# SearXNG UI at http://localhost:8080

docker compose down           # stop and remove containers
docker compose down -v        # also remove volumes
```

### Docker — full stack Linux deploy (`docker-compose.full.yml`)
```bash
cp .env.example .env
docker compose -f docker-compose.full.yml up --build -d
docker compose -f docker-compose.full.yml up -d
docker compose -f docker-compose.full.yml logs -f agent-app

# Run CLI commands inside the running container
docker exec -it stock-agent uvicorn src.server:app --host 0.0.0.0 --port 5000
docker exec -it stock-agent python -m src.main --ticker RELIANCE.NS

# Rebuild after code changes
docker compose -f docker-compose.full.yml up -d --build
```

### Docker — useful one-liners
```bash
docker compose build --no-cache   # rebuild image without cache
docker compose ps                 # check container status
docker logs -f stock-agent-web    # tail agent logs
docker exec -it stock-agent-web bash  # shell into agent container
```

---

## Graph Node Summary

| # | Node | Tool used | LLM? |
|---|---|---|---|
| 1 | `screener` | pandas-ta, yfinance | No |
| 2 | `analyst` | LLM (JSON mode) | Yes |
| 3 | `news` | SearxNG + LLM | Yes |
| 4 | `probability` | Pure Python scoring + LLM narrative | Yes (narrative only) |
| 5 | `reporter` | String formatting | No |

**Data flow:**
```
yfinance (6mo OHLCV)
  ↓ parquet cache (data/cache/{TICKER}_{DATE}.parquet)
screener → 5 strategies (pure Python)
  ↓ hits
analyst → LLM grades quality A/B/C, confirms entry/SL/target, computes R:R in Python
  ↓ analyses
news → SearxNG search + LLM sentiment
  ↓ sentiment + risk_flag
probability → deterministic confluence score + LLM narrative
  ↓ confidence %
reporter → markdown render → reports/{YYYY-MM-DD}.md
```

---

## Strategy Contract

Every strategy under `src/strategies/` must expose exactly this interface:

```python
def scan(df: pd.DataFrame, index_df: pd.DataFrame) -> dict | None:
    """
    Returns a hit dict or None.
    Hit dict keys: strategy, entry_hint, sl_hint, target_hint, raw_features (dict of scalars).
    Never do LLM calls or I/O here. Pure pandas computation only.
    """
```

`raw_features` must contain scalar values only (no arrays). Include `atr_14` wherever available — the reporter uses it to calculate expected timeframe.

---

## Adding a New Strategy

1. Create `src/strategies/my_strategy.py` with the `scan()` contract above.
2. Import and add it to the `STRATEGIES` list in `src/strategies/__init__.py`.
3. Add a row to `_STRATEGY_BOUNDS` in `src/nodes/reporter.py` with `(min_days, max_days)`.
4. Add a fixture-based unit test in `tests/test_strategies.py`.

---

## SSE Event Bus

`src/tools/events.py` provides a per-run `asyncio.Queue`. Pass the queue through `AgentState["event_queue"]` so nodes can emit progress events. In CLI mode, pass `None`; nodes must guard with `if state.get("event_queue")`.

---

## Code Style

- Python 3.12+, type hints everywhere, no `Any` unless unavoidable.
- `async def` for all node functions and tool calls (they all do I/O).
- Flat, readable code — no over-abstraction. One strategy per file, one node per file.
- No commented-out code, no unused imports.
