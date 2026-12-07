"""
fitness.py - Fast vectorised long/flat backtest used as the GA fitness function.

Rules (mirrored in the Freqtrade strategy):
  BUY  signal -> go long (if flat)
  SELL signal -> go flat (if long)
  HOLD        -> keep current position
A signal at candle t is executed at candle t+1 (no lookahead), with a fee per side.

Abbreviations used below:
    pos         = position per candle: 1.0 = holding the coin (long), 0.0 = in cash (flat)
    held        = pos shifted by one candle (what we actually hold, after the 1-candle delay)
    strat       = per-candle log return of the strategy, after fees
    equity      = account value over time, starting at 1.0
    max_dd      = maximum drawdown: the worst drop from a previous peak (0.25 = -25%)
    sharpe_like = Sharpe-style ratio: average return / its standard deviation, scaled
                  by the square root of the number of candles (higher = smoother gains)
    n_trades    = number of position changes; one buy + one sell counts as 2
    buy_hold    = return of simply buying at the start and holding to the end
"""
import numpy as np

BUY, HOLD, SELL = 0, 1, 2


def positions_from_actions(actions: np.ndarray) -> np.ndarray:
    pos = np.zeros(len(actions))
    p = 0.0
    for i, a in enumerate(actions):
        if a == BUY:
            p = 1.0
        elif a == SELL:
            p = 0.0
        pos[i] = p
    return pos


def backtest(actions: np.ndarray, log_returns: np.ndarray, fee: float = 0.001) -> dict:
    """log_returns[t] = log(close[t] / close[t-1])."""
    pos = positions_from_actions(actions)
    held = np.concatenate([[0.0], pos[:-1]])          # execute next candle
    trades = np.abs(np.diff(np.concatenate([[0.0], held])))
    strat = held * log_returns - trades * fee
    equity = np.exp(np.cumsum(strat))
    peak = np.maximum.accumulate(equity)
    max_dd = float(np.max(1 - equity / peak)) if len(equity) else 0.0
    std = strat.std()
    return {
        "total_return": float(equity[-1] - 1) if len(equity) else 0.0,
        "buy_hold": float(np.exp(log_returns.sum()) - 1),
        "max_drawdown": max_dd,
        "sharpe_like": float(strat.mean() / std * np.sqrt(len(strat))) if std > 0 else 0.0,
        "n_trades": int(trades.sum()),
        "time_in_market": float(held.mean()),
    }


def score(stats: dict, min_trades: int = 10) -> float:
    """Single number the GA maximises. Tune these weights - this IS your strategy design."""
    if stats["n_trades"] < min_trades:          # a net that never trades isn't learning
        return -1.0
    return (stats["sharpe_like"]
            - 2.0 * stats["max_drawdown"]           # punish deep drawdowns
            - 0.002 * stats["n_trades"])            # mild penalty for overtrading
