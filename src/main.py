"""
CLI entry point.
Usage:
  python -m src.main --universe nifty50
  python -m src.main --universe nifty500
  python -m src.main --ticker RELIANCE.NS
  python -m src.main --ticker RELIANCE.NS --dry-run
"""
from __future__ import annotations

import argparse
import asyncio
import sys
from datetime import date

from rich.console import Console
from rich.markdown import Markdown

from src.universe.loader import load_universe

console = Console()


def _build_initial_state(universe: list[str], dry_run: bool) -> dict:
    return {
        "run_date": date.today().isoformat(),
        "universe": universe,
        "market_trend": "neutral",
        "nifty_pct_change": 0.0,
        "shortlisted": [],
        "strategy_hits": {},
        "analyses": {},
        "final_report": "",
        "errors": [],
        "event_queue": None,  # CLI mode — no SSE
    }


async def _run_dry(universe: list[str]) -> None:
    """Dry-run: fetch data + run strategies only. No LLM, no SearxNG."""
    from src.tools.data import fetch_ohlcv, fetch_index
    from src.strategies import STRATEGIES

    console.print("[bold yellow]--- DRY RUN (no LLM / SearxNG) ---[/bold yellow]")

    try:
        index_df = await asyncio.to_thread(fetch_index)
        console.print(f"[green]✓[/green] Nifty 50 fetched: {len(index_df)} bars")
    except Exception as exc:
        console.print(f"[red]✗ Nifty fetch failed:[/red] {exc}")
        index_df = __import__("pandas").DataFrame()

    hits: list[str] = []
    for ticker in universe:
        try:
            df = await asyncio.to_thread(fetch_ohlcv, ticker)
            if df.empty:
                console.print(f"  [dim]{ticker}: empty data[/dim]")
                continue
            matched = False
            for fn in STRATEGIES:
                result = fn(df, index_df)
                if result:
                    console.print(f"  [green]✓ {ticker}[/green] → {result['strategy']}")
                    hits.append(ticker)
                    matched = True
                    break
            if not matched:
                console.print(f"  [dim]{ticker}: no setup[/dim]")
        except Exception as exc:
            console.print(f"  [red]✗ {ticker}: {exc}[/red]")

    console.print(f"\n[bold]Dry run complete. {len(hits)}/{len(universe)} tickers matched.[/bold]")


async def _run_full(universe: list[str]) -> None:
    """Full graph run with LLM and SearxNG."""
    from src.graph import compiled_graph

    initial = _build_initial_state(universe, dry_run=False)

    console.print(f"[bold]Scanning {len(universe)} tickers…[/bold]")
    final_state = await compiled_graph.ainvoke(initial)

    report = final_state.get("final_report", "No report generated.")
    console.print(Markdown(report))

    if final_state.get("errors"):
        console.print("\n[yellow]Warnings:[/yellow]")
        for e in final_state["errors"]:
            console.print(f"  [dim]{e}[/dim]")


def main() -> None:
    parser = argparse.ArgumentParser(description="Stock Analyst Agent CLI")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--universe", choices=["nifty50", "nifty500"], help="Universe to scan")
    group.add_argument("--ticker", metavar="TICKER", help="Single ticker (e.g. RELIANCE.NS)")
    parser.add_argument("--dry-run", action="store_true", help="Fetch data + strategies only; skip LLM")
    args = parser.parse_args()

    if args.ticker:
        universe = [args.ticker]
    else:
        try:
            universe = load_universe(args.universe)
        except FileNotFoundError as exc:
            console.print(f"[red]Error:[/red] {exc}")
            sys.exit(1)

    if args.dry_run:
        asyncio.run(_run_dry(universe))
    else:
        asyncio.run(_run_full(universe))


if __name__ == "__main__":
    main()
