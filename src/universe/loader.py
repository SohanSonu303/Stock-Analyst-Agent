"""Universe loader — reads ticker lists from text files."""
from __future__ import annotations

from pathlib import Path

_DIR = Path(__file__).parent


def load_universe(name: str) -> list[str]:
    """
    Load a list of tickers from a universe file.
    `name` should be "nifty50" or "nifty500".
    """
    path = _DIR / f"{name}.txt"
    if not path.exists():
        raise FileNotFoundError(f"Universe file not found: {path}")
    tickers = [
        line.strip()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    ]
    return tickers
