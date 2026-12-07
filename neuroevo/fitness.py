"""
fitness.py - Fast long/flat backtest and the score the GA (Genetic Algorithm) maximises.

Trading rules (mirrored in the Freqtrade strategy):
  BUY  signal -> go long (if flat)
  SELL signal -> go flat (if long)
  HOLD        -> keep current position
  A signal at candle t is executed at the close of candle t (= open of t+1), so the
  network never trades on a price it hasn't seen yet. Each buy and each sell pays a fee.
  While long, a hard stoploss sells as soon as a candle's low touches entry price x (1 - 8%),
  the same way Freqtrade's backtest does. The network can't override it.

Abbreviations used below:
    O, H, L, C  = Open, High, Low, Close price of each candle
    lr          = log return of one candle, log(close[t] / close[t-1])
    held        = 1.0 for every candle where we own the coin, 0.0 when in cash
    strat       = per-candle log return of the strategy, after fees
    equity      = account value over time, starting at 1.0
    max_dd      = maximum drawdown: the worst drop from a previous peak (0.25 = -25%)
    B&H         = buy & hold: buy at the start, never sell
    alpha       = timing skill: strategy return minus what random timing with the same
                  time in market would have earned (see score())
    SL          = stoploss
    njit        = numba's "no-Python just-in-time" compiler: turns the candle loop below
                  into machine code, about 100x faster. Optional: without numba the same
                  code runs as plain Python, just slower.
"""
import numpy as np

try:
    from numba import njit
except ImportError:                       # numba missing: run the loop as normal Python
    def njit(f):
        return f

BUY, HOLD, SELL = 0, 1, 2

# Kraken Pro spot fees, lowest tier, since July 2026 (https://www.kraken.com/ca/pro/fees):
# 0.80% "taker" (an order that fills at once) and 0.40% "maker" (a limit order that waits).
# We train on the worse one, so a net that survives it has some margin.
KRAKEN_TAKER_FEE = 0.008
KRAKEN_MAKER_FEE = 0.004
STOPLOSS = 0.08                           # must match NeuroEvoStrategy.stoploss (-0.08)
HOURS_PER_YEAR = 24 * 365


@njit
def _simulate(actions, o, h, l, c, fee_log, stoploss, cooldown, min_hold, reentry_ok):
    """Walk the candles one by one, like a small state machine (FLAT <-> LONG).

    cooldown = number of candles after a stoploss exit during which BUY is ignored, like
    Freqtrade's StoplossGuard protection. Without it the net can buy straight back in and
    the stoploss protects nothing.

    min_hold = minimum number of candles to stay in after an entry, and in cash after a
    SELL signal exit (0 = off). Stoploss exits ignore it (the cooldown applies to them).

    reentry_ok[t] = False blocks a BUY at candle t once the coin has been exited at least once
    (first entries are free); all True = off.

    Returns (strat, held, entries, stop_exits). strat[t] is the log return earned during candle t.
    fee_log is log(1 - fee): adding it to a log return removes the fee.
    """
    n = len(actions)
    strat = np.zeros(n)
    held = np.zeros(n)
    entries = 0
    stop_exits = 0
    long_ = False
    stop_price = 0.0
    blocked_until = -1                    # no entries while t <= blocked_until
    entry_t = -1                          # candle of the last entry
    exited = False                        # any exit yet (for reentry_ok)
    for t in range(n):
        if long_:
            held[t] = 1.0
            if l[t] <= stop_price:
                # Stoploss hit during this candle. If the candle already opened below the
                # stop (a gap down), the sell fills at the open, like in Freqtrade.
                exit_price = o[t] if o[t] < stop_price else stop_price
                strat[t] = np.log(exit_price / c[t - 1]) + fee_log
                long_ = False
                exited = True
                stop_exits += 1
                blocked_until = t + cooldown
            else:
                strat[t] = np.log(c[t] / c[t - 1])
        # Act on this candle's signal at its close. With cooldown 0, a BUY right after a
        # stoploss exit still counts: Freqtrade would re-enter at the next candle's open too.
        if (not long_ and actions[t] == BUY and t < n - 1 and t > blocked_until
                and (reentry_ok[t] or not exited)):
            long_ = True
            entries += 1
            entry_t = t
            stop_price = c[t] * (1.0 - stoploss)
            strat[t] += fee_log           # entry fee
        elif long_ and actions[t] == SELL and t - entry_t >= min_hold:
            long_ = False
            exited = True
            strat[t] += fee_log           # exit fee
            blocked_until = max(blocked_until, t + min_hold - 1)
    return strat, held, entries, stop_exits


def backtest(actions, o, h, l, c, fee: float = KRAKEN_TAKER_FEE,
             stoploss: float = STOPLOSS, candle_hours: float = 1.0,
             cooldown_hours: float = 0.0, min_hold_hours: float = 0.0,
             reentry_ok=None) -> dict:
    """Backtest one coin. Arrays are aligned candle by candle. stoploss=0 turns the stop off.
    candle_hours = length of one candle in hours (1 for 1h candles, 24 for daily).
    cooldown_hours = no new buy for this long after a stoploss exit (0 = off).
    min_hold_hours = stay in (after a buy) or out (after a SELL signal) at least this long.
    reentry_ok = optional bool per candle: after the first exit, buy only where True."""
    a = np.asarray(actions, dtype=np.int64)
    o, h, l, c = (np.asarray(x, dtype=np.float64) for x in (o, h, l, c))
    sl = stoploss if stoploss > 0 else 1.0           # 100% stop = never triggers
    strat, held, entries, stop_exits = _simulate(a, o, h, l, c, np.log1p(-fee), sl,
                                                 int(round(cooldown_hours / candle_hours)),
                                                 int(round(min_hold_hours / candle_hours)),
                                                 np.ones(len(a), dtype=np.bool_) if reentry_ok is None
                                                 else np.asarray(reentry_ok, dtype=np.bool_))
    equity = np.exp(np.cumsum(strat))
    peak = np.maximum.accumulate(equity)
    bh_log = float(np.log(c[-1] / c[0]))
    years = len(c) * candle_hours / HOURS_PER_YEAR
    exposure = float(held.mean())
    log_ret = float(strat.sum())
    return {
        "total_return": float(equity[-1] - 1),
        "buy_hold": float(np.exp(bh_log) - 1),
        "log_return": log_ret,
        "buy_hold_log": bh_log,
        "alpha_per_year": (log_ret - exposure * bh_log) / years,
        "max_drawdown": float(np.max(1 - equity / peak)),
        "round_trips": int(entries),
        "stop_exits": int(stop_exits),
        "time_in_market": exposure,
        "years": years,
        "equity": equity,
        "held": held,                                 # 1.0 on candles in the coin, 0.0 in cash
        "strat": strat,                               # per-candle strategy log return
        "market": np.concatenate(([0.0], np.diff(np.log(c)))),   # per-candle coin log return
        "candle_hours": candle_hours,
    }


def piece_alphas(st: dict, piece_days: int) -> np.ndarray:
    """Alpha per year of each `piece_days`-day piece of one coin's backtest (0 = one piece).

    The pieces use the time in market of the WHOLE period, so their alphas add up exactly to
    the whole-period alpha. (Scoring each piece with its own time in market would miss a net
    that sits in the coin through a bad quarter and in cash through a good one.)
    """
    n = len(st["strat"])
    per_piece = piece_days * 24 / st["candle_hours"]
    k = max(1, round(n / per_piece)) if piece_days else 1
    x = st["time_in_market"]
    out = []
    for strat, market in zip(np.array_split(st["strat"], k), np.array_split(st["market"], k)):
        years = len(strat) * st["candle_hours"] / HOURS_PER_YEAR
        out.append((strat.sum() - x * market.sum()) / years)
    return np.array(out)


def score(per_coin: list[dict], piece_days: int = 90, combine: str = "spread",
          spread_weight: float = 0.5, min_round_trips_per_year: float = 1.0) -> float:
    """One number for the GA, from the backtests of ALL coins on the same period.

    Per coin we measure timing skill ("alpha"):
        alpha = strategy log return - time_in_market x buy&hold log return
    A net that is in the market at random hours, for a fraction x of the time, earns on
    average x times the market move. So:
        always in cash      -> alpha = 0      (sitting in cash can't win)
        always holding      -> alpha = 0      (just copying the market can't win either)
        random in and out   -> alpha < 0      (it pays fees for nothing)
        in for the good hours, out for the bad ones -> alpha > 0
    It is per year, so periods of different lengths compare fairly.

    Every coin's period is cut into pieces of `piece_days` days. How the pieces of all coins
    become one number (`combine`):
        "spread": mean alpha minus half the spread (standard deviation)
        "worst":  mean alpha of the worst third of the pieces: the net is judged by its bad
                  coins and bad seasons, so it can't hide them behind a few great ones
    A net that
    is great on one coin or in one season and bad elsewhere ranks low: we want a rule that
    works on every coin, in every season. This is our main defence against memorising one
    chart (overfitting).
    """
    trips_per_year = np.mean([s["round_trips"] / s["years"] for s in per_coin])
    if trips_per_year < min_round_trips_per_year:    # a net that (almost) never trades
        return -1.0                                  # isn't learning anything
    alphas = np.concatenate([piece_alphas(s, piece_days) for s in per_coin])
    if combine == "worst":
        worst = np.sort(alphas)[:max(1, len(alphas) // 3)]
        return float(worst.mean())
    return float(alphas.mean() - spread_weight * alphas.std())
