"""
Strategy registry. Each strategy exposes scan(df, index_df) -> dict | None.
To add a new strategy: create a module here and append it to STRATEGIES.
"""
from src.strategies.breakout_retest import scan as breakout_retest
from src.strategies.ema_pullback import scan as ema_pullback
from src.strategies.relative_strength import scan as relative_strength
from src.strategies.volume_climax import scan as volume_climax
from src.strategies.fib_pullback import scan as fib_pullback

# Ordered by priority — first match per ticker wins
STRATEGIES = [
    breakout_retest,
    ema_pullback,
    relative_strength,
    volume_climax,
    fib_pullback,
]
