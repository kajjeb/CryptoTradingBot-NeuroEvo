"""
market_data.py - Load candles for several coins, compute the network inputs, split by date.

All coins are split at the SAME calendar dates, so "validate" means the same months for
every coin and nothing from a later period leaks into an earlier one.

Abbreviations used below:
    OHLCV    = Open, High, Low, Close, Volume: the 5 numbers in each candle
    X        = feature matrix: one row per candle, one column per network input
    O, H, L, C = Open, High, Low, Close price arrays
    .feather = the fast binary table format Freqtrade saves candles in
    UTC      = Coordinated Universal Time (all exchange timestamps use it)
"""
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
STRATEGY_DIR = REPO_ROOT / "user_data" / "strategies"
sys.path.insert(0, str(STRATEGY_DIR))     # use the strategy's own features.py (one copy, no drift)
from features import compute_features  # noqa: E402
from features_slow import compute_slow_features  # noqa: E402

SPLITS = {"train": (0.0, 0.6), "validate": (0.6, 0.8), "test": (0.8, 1.0)}


@dataclass
class Coin:
    """One coin's candles, ready for the backtest. Every array has one entry per candle."""
    name: str
    date: pd.Series
    X: np.ndarray
    o: np.ndarray
    h: np.ndarray
    l: np.ndarray
    c: np.ndarray
    hours: float = 1.0                    # length of one candle in hours
    data_start: pd.Timestamp | None = None  # first candle in the file, before the warm-up is cut

    def window(self, start, end) -> "Coin":
        """The candles with start <= date < end."""
        m = ((self.date >= start) & (self.date < end)).to_numpy()
        return Coin(self.name, self.date[m].reset_index(drop=True), self.X[m],
                    self.o[m], self.h[m], self.l[m], self.c[m], self.hours, self.data_start)


def read_candles(path: Path, hours: int = 1) -> pd.DataFrame:
    """hours > 1 merges the 1h candles into longer ones (4 = 4h candles, 24 = daily)."""
    df = pd.read_feather(path).rename(columns=str.lower)
    if hours > 1:
        df = (df.set_index("date").resample(f"{hours}h")
              .agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"})
              .dropna().reset_index())
    return df


def make_coin(name: str, df: pd.DataFrame, hours: int, inputs: str = "fast",
              btc: pd.DataFrame | None = None) -> Coin:
    """inputs: "fast" = features.py (hours), "slow" = features_slow.py (days to months),
    "slow3" = the same with every lookback x3 (a slower second family, trial 51)."""
    if inputs in ("slow", "slow3"):
        btc_close = None
        if btc is not None:   # BTC's closes on this coin's dates (missing hours: last known)
            btc_close = (btc.set_index("date")["close"].reindex(df["date"]).ffill()
                         .reset_index(drop=True))
        X = compute_slow_features(df, btc_close, 3 if inputs == "slow3" else 1).to_numpy()
    else:
        X = compute_features(df).to_numpy()
    ok = ~np.isnan(X).any(axis=1)          # drop the warm-up candles (inputs not ready)
    start = df["date"].iloc[0]
    df = df[ok].reset_index(drop=True)
    return Coin(name, df["date"], X[ok], *(df[k].to_numpy(float) for k in ("open", "high", "low", "close")),
                float(hours), start)


def load_coin(path: Path, hours: int = 1, inputs: str = "fast", btc=None) -> Coin:
    name = path.name.split("-")[0].replace("_", "/")          # BTC_USDT-1h.feather -> BTC/USDT
    return make_coin(name, read_candles(path, hours), hours, inputs, btc)


def load_coins(paths: list[str], hours: int = 1, inputs: str = "fast") -> list[Coin]:
    """Accepts .feather files and/or folders (every *-1h.feather file inside)."""
    files = []
    for p in map(Path, paths):
        files += sorted(p.glob("*-1h.feather")) if p.is_dir() else [p]
    btc = None
    if inputs == "slow":
        btc_files = [f for f in files if f.name.startswith("BTC_")]
        if btc_files:
            btc = read_candles(btc_files[0], hours)
    return [load_coin(f, hours, inputs, btc) for f in files]


def synthetic_coins(n_coins: int = 3, n: int = 8000) -> list[Coin]:
    """Random-walk coins with slowly changing drift, for a quick smoke test of the code."""
    rng = np.random.default_rng(0)
    coins = []
    for k in range(n_coins):
        drift = np.repeat(rng.choice([-4e-4, 0, 4e-4], n // 200 + 1), 200)[:n]
        close = 100 * np.exp(np.cumsum(drift + rng.normal(0, 0.008, n)))
        df = pd.DataFrame({"date": pd.date_range("2022-12-01", periods=n, freq="h", tz="UTC"),
                           "open": np.concatenate(([close[0]], close[:-1])),
                           "high": close * 1.004, "low": close * 0.996, "close": close,
                           "volume": rng.lognormal(10, 0.5, n)})
        path = Path(f"/tmp/SYN{k}_USDT-1h.feather")
        df.to_feather(path)
        coins.append(load_coin(path))
    return coins


def split_dates(coins: list[Coin]) -> dict:
    """Calendar boundaries of train / validate / test, shared by all coins."""
    # Split on the files' own dates, not on what is left after the warm-up, so the fast and
    # the slow inputs (200-day warm-up) are tested on the same calendar periods.
    start = min(c.data_start if c.data_start is not None else c.date.iloc[0] for c in coins)
    end = max(c.date.iloc[-1] for c in coins) + pd.Timedelta(hours=1)
    return {name: (start + (end - start) * a, start + (end - start) * b)
            for name, (a, b) in SPLITS.items()}
