"""
features_slow.py - A second set of 9 network inputs, aimed at slow, large moves.

Why: step 2 showed the fast inputs in features.py carry a signal worth less than 0.05% per
trade, far below Kraken's 0.40% fee. To pay that fee a net has to catch moves of several
percent and trade a few times a month, so these inputs look back days to months.
Every lookback is in DAYS, so the inputs mean the same thing on 1h, 4h or daily candles.
Same 9-6-3 network shape as before: only the meaning of the 9 inputs changes.

Like features.py, this exact function is used by the evolver and (later) by the Freqtrade
strategy. Every input uses only past and current candles and is squashed to (-1, 1).

Abbreviations used below:
    SMA     = Simple Moving Average: plain average of the last N closes
    sma50d  = SMA over 50 days; sma200d = over 200 days (the classic "200-day line")
    ret_Nd  = log return over the last N days
    vol_d   = typical daily move: standard deviation of daily log returns over 30 days
    z       = "how unusual": a move divided by the typical move for that length of time
    dd_90d  = drawdown: how far below its highest close of the last 90 days the coin is
    btc_    = the same measure computed on Bitcoin, given to every coin: crypto coins tend
              to move with BTC, so its trend is a market-wide signal
    tanh    = hyperbolic tangent, squashes any number smoothly into (-1, 1)
    c       = close price
    per_day = candles per day (24 for 1h candles, 6 for 4h, 1 for daily)
"""
import numpy as np
import pandas as pd

SLOW_FEATURE_NAMES = [
    "ret_7d", "ret_30d",             # momentum over a week and a month
    "dist_sma50d", "dist_sma200d",   # where the price sits against its medium and long trend
    "sma50d_slope",                  # is the medium trend rising or falling
    "dd_90d",                        # how deep in a hole the coin is
    "vol_regime",                    # calm or wild compared with the last 3 months
    "btc_dist_sma50d", "btc_ret_30d",  # the market's trend (Bitcoin)
]
WARMUP_DAYS = 200                    # the slowest input (sma200d) needs 200 days of history

# Lookbacks in days. scale=3 gives a slower second family (tested as a 4th voter in
# new_data_test.py, trial 51); the trading strategy always uses scale 1. The long average
# stops at 400 days (not 600) so the archive has enough history to warm it up.
_LOOKBACKS = {1: dict(r1=7, r2=30, ma1=50, ma2=200, slope=10, dd=90, vol=30, regime=90),
              3: dict(r1=21, r2=90, ma1=150, ma2=400, slope=30, dd=270, vol=90, regime=270)}


def _per_day(dates: pd.Series) -> int:
    hours = (dates.iloc[1] - dates.iloc[0]).total_seconds() / 3600
    return max(1, round(24 / hours))


def _trend_parts(c: pd.Series, per_day: int, scale: int = 1) -> dict:
    """Inputs that only need one coin's closes. Used for the coin itself and for BTC.
    The column names keep the scale-1 lookbacks (ret_7d...) so the 9-input layout stays."""
    L = _LOOKBACKS[scale]
    d = lambda days: int(days * per_day)                       # noqa: E731  days -> candles
    lc = np.log(c)
    vol_d = lc.diff().rolling(d(L["vol"])).std() * np.sqrt(per_day)  # typical daily move
    sma50 = c.rolling(d(L["ma1"])).mean()
    sma200 = c.rolling(d(L["ma2"])).mean()
    return {
        "ret_7d": lc.diff(d(L["r1"])) / (vol_d * np.sqrt(L["r1"]) + 1e-9),
        "ret_30d": lc.diff(d(L["r2"])) / (vol_d * np.sqrt(L["r2"]) + 1e-9),
        "dist_sma50d": np.log(c / sma50) / (vol_d * np.sqrt(L["ma1"] / 2) + 1e-9),
        "dist_sma200d": np.log(c / sma200) / (vol_d * np.sqrt(L["ma2"] / 2) + 1e-9),
        "sma50d_slope": np.log(sma50).diff(d(L["slope"])) / (vol_d * np.sqrt(L["slope"]) + 1e-9),
        "dd_90d": np.log(c / c.rolling(d(L["dd"])).max()) / (vol_d * np.sqrt(L["dd"] / 3) + 1e-9),
        "vol_d": vol_d,
    }


def compute_slow_features(df: pd.DataFrame, btc_close: pd.Series | None = None,
                          scale: int = 1) -> pd.DataFrame:
    """df: columns date, open, high, low, close, volume (any candle length).
    btc_close: BTC closes on the same dates (same index as df). None = use the coin itself.
    Returns the 9 SLOW_FEATURE_NAMES columns; the first WARMUP_DAYS are NaN (not ready)."""
    per_day = _per_day(df["date"])
    own = _trend_parts(df["close"], per_day, scale)
    btc = _trend_parts(btc_close if btc_close is not None else df["close"], per_day, scale)
    f = pd.DataFrame(index=df.index)
    for k in SLOW_FEATURE_NAMES[:6]:
        f[k] = own[k]
    f["vol_regime"] = np.log(own["vol_d"] / own["vol_d"].rolling(int(_LOOKBACKS[scale]["regime"] * per_day)).mean())
    f["btc_dist_sma50d"] = btc["dist_sma50d"]
    f["btc_ret_30d"] = btc["ret_30d"]
    return np.tanh(f.clip(-5, 5) / 2)   # soft squash to (-1, 1)
