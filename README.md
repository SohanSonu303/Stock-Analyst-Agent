# Stock-Analyst-Agent

A LangGraph multi-agent system that scans the Indian stock market (NSE/BSE) daily, identifies high-probability swing-trade setups using 5 technical strategies, and generates structured trade-plan reports with entry/SL/target and a confluence-based probability score.

> For architecture, run commands, code style, and developer reference — see [CLAUDE.md](CLAUDE.md).

---

## What This Project Does Best

- **Automated daily screening** — scans NIFTY50 or NIFTY500, no manual chart review
- **Trade-ready output** — entry, stop loss, target, R:R ratio, and confidence score calculated automatically
- **Confluence scoring** — combines technical grade + market trend + news sentiment into a single 0–100% confidence number
- **Date-wise reports** — every run saves `reports/YYYY-MM-DD.md`; yesterday's reports are always accessible
- **Pure Python math** — all indicators computed via `pandas-ta`; LLM only writes reasoning narratives

---

## The 5 Trading Strategies

Strategies run in priority order — **first match per ticker wins**. All indicators are computed in Python, never by the LLM.

### 1. Breakout & Retest
**Trigger:** Close breaks above 20-day high · Volume ≥ 2× average · Price above 50 EMA

**Psychology:** High-volume breakout = institutional hands pushing out of accumulation.

**Typical duration:** 2–5 trading days

---

### 2. EMA Pullback
**Trigger:** Stock above 200 SMA (uptrend) · Low touches 50 EMA today · Closes green · RSI < 70

**Psychology:** Institutions buy at the 50 EMA "fair value" during uptrends.

**Typical duration:** 3–8 trading days

---

### 3. Relative Strength vs Nifty
**Trigger:** Outperforms Nifty by ≥5% (20-day) · On a red Nifty day the stock stays flat/green · Above 50 EMA

**Psychology:** Stocks refusing to fall during market weakness = institutional accumulation.

**Typical duration:** 4–10 trading days

---

### 4. Volume Climax
**Trigger:** Highest volume in 120 days · Small candle body (body/range < 35%) · Price within 3% of 6-month low

**Psychology:** Retail panic-selling absorbed by smart money = reversal setup.

**Typical duration:** 5–12 trading days

---

### 5. Fibonacci Golden Pocket Pullback
**Trigger:** Recent rally ≥10% · Pullback into 50–61.8% Fibonacci zone · Green candle today · Above swing low

**Psychology:** Global algorithms place buy orders in the golden pocket — self-fulfilling bounce.

**Typical duration:** 3–7 trading days

---

## Daily Report Output

Each setup in `reports/YYYY-MM-DD.md` looks like:

```
### TICKER.NS
Strategy: Fib Pullback | Setup Grade: B | Confidence: 60%
██████░░░░ 60%

Setup: [LLM reasoning narrative]

Catalyst / News: Neutral — [SearxNG summary]

| | Price (₹) |
|---|---|
| Entry | 1,234.50 |
| Stop Loss | 1,200.00 |
| Target | 1,320.00 |
| Risk:Reward | 1 : 2.5 |
| Expected Timeframe | ~5 trading days |
```

**Expected Timeframe** is calculated per setup: `(target − entry) ÷ (ATR × 0.5)`, clamped to the strategy's typical range.

---

## How to Select the Best Trades

Apply these filters to the daily report in order:

1. **Confidence ≥ 75%** — minimum threshold for swing trades
2. **Risk:Reward ≥ 1:2.5** — ensures upside is 2.5× the risk
3. **Setup Grade = A** — highest-conviction setups only
4. **News Sentiment = Positive** — bullish catalyst improves follow-through
5. **Use today's report** — setups older than 1 day may have moved

```
Daily Report → filter → 2–5 actionable trades
```

---

## Quick Start

```bash
cp .env.example .env       # add your OPENROUTER_API_KEY
docker compose up --build -d
# UI → http://localhost:5001
# SearxNG → http://localhost:8080
```

For local dev without Docker and all CLI options, see [CLAUDE.md → Run Commands](CLAUDE.md).

---

## Daily Workflow

1. Run the agent (once per trading day, before market open)
2. Open `reports/YYYY-MM-DD.md`
3. Apply the selection filters above
4. Place orders in your broker (manual execution)
5. Track P&L vs. the entry/SL/target in the report

---

## Rules for Trading This System

- **Always use the stop loss** — it's calculated from ATR, not arbitrary
- **Don't trade C-grade setups** — the analyst node already drops them, but don't manually override
- **Don't use yesterday's setups** — prices have moved, patterns are stale
- **Exit if price stalls past the expected timeframe** — setup has failed, cut the trade

---

## FAQ

**Q: How often should I run the agent?**
Once per trading day before market open. The parquet cache avoids re-downloading data within the same day.

**Q: Can I backtest these strategies?**
Not yet — forward-scan only. Historical reports are in `reports/`.

**Q: What's the win rate?**
Unknown — depends on your execution and market regime. Track your own P&L.

**Q: Can I add a custom strategy?**
Yes. See [CLAUDE.md → Adding a New Strategy](CLAUDE.md).

**Q: Is this trading advice?**
No. This tool identifies technical setups. All trading decisions and risk management are yours.
