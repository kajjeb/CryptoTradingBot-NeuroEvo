"""
features.py - The 9 network inputs, computed from OHLCV candles.

IMPORTANT: this exact function is used by BOTH the evolver and the Freqtrade
strategy, so training and live trading see identical inputs. Every feature is
squashed to roughly [-1, 1] and uses only past/current candles (no lookahead).

Abbreviations used below:
    OHLCV  = Open, High, Low, Close, Volume: the 5 numbers in each candle
    EMA    = Exponential Moving Average (recent candles weigh more than old ones)
    ema20  = EMA over about 20 candles (20 hours on the 1h timeframe)
    RSI    = Relative Strength Index, 0..100; above 70 "overbought", below 30 "oversold"
    ret_N  = log return over the last N candles
    vol24  = volatility: standard deviation of 1-candle returns over 24 candles
    z      = z-score: how many standard deviations a value is from its recent average
    tanh   = hyperbolic tangent, squashes any number smoothly into (-1, 1)
    c, v   = close price, volume
    up, dn = average up-moves and down-moves (inside the RSI)
"""
import numpy as np
import pandas as pd

FEATURE_NAMES = [
    "ret_1", "ret_4", "ret_24",      # momentum at 3 horizons
    "rsi_14",                        # overbought / oversold
    "dist_ema20", "dist_ema50",      # trend position
    "ema20_slope",                   # trend direction
    "volatility_24",                 # regime
    "volume_z",                      # unusual activity
]


def _rsi(close: pd.Series, n: int = 14) -> pd.Series:
    d = close.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def compute_features(df: pd.DataFrame) -> pd.DataFrame:
    """df needs columns: open, high, low, close, volume. Returns 9 feature columns."""
    c, v = df["close"], df["volume"]
    ema20 = c.ewm(span=20, adjust=False).mean()
    ema50 = c.ewm(span=50, adjust=False).mean()
    r1 = np.log(c).diff()
    vol24 = r1.rolling(24).std()

    f = pd.DataFrame(index=df.index)
    # scale returns by recent volatility so the net sees "how unusual", not raw %
    f["ret_1"] = r1 / (vol24 + 1e-9)
    f["ret_4"] = np.log(c).diff(4) / (vol24 * 2 + 1e-9)
    f["ret_24"] = np.log(c).diff(24) / (vol24 * 5 + 1e-9)
    f["rsi_14"] = (_rsi(c) - 50) / 50
    f["dist_ema20"] = (c / ema20 - 1) / (vol24 * 3 + 1e-9)
    f["dist_ema50"] = (c / ema50 - 1) / (vol24 * 5 + 1e-9)
    f["ema20_slope"] = np.log(ema20).diff(4) / (vol24 + 1e-9)
    f["volatility_24"] = vol24 / (vol24.rolling(240, min_periods=24).mean() + 1e-9) - 1
    lv = np.log(v + 1)
    f["volume_z"] = (lv - lv.rolling(48).mean()) / (lv.rolling(48).std() + 1e-9)

    return np.tanh(f.clip(-5, 5) / 2)   # soft squash to (-1, 1)
