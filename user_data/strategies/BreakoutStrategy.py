"""
BreakoutStrategy.py - benchmark: long-only breakout, voted over several lookbacks.

Our own simplified version of the rule in "Catching Crypto Trends" (Zarattini, Pagani,
Barbon 2025), written from the paper's description (report idea 18). It is the
strongest published long/flat multi-coin rule we know of, so it is a hard benchmark.

For each lookback N in LOOKBACKS (days), one "voter" follows this rule on daily candles:
    enter  when the daily close is the highest close of the last N days (a breakout)
    exit   when the daily close falls below the middle of the N-day channel
           (halfway between the highest high and lowest low of the last N days);
           that line only rises during a trend, so it works as a trailing stop
The bot holds the coin while at least half of the voters are in.

Differences from the paper (kept simple on purpose, see doc/step3-paper-trade.md):
  - the paper scales the position by the share of voters that are in and by
    volatility; here a coin is either fully in (its 1/9 share) or out
  - lookbacks 10 to 160 days instead of 5 to 360 (Kraken serves 720 daily candles)

Abbreviations:
    lookback   = how many past days a rule looks at
    channel    = band between the highest high and lowest low of the last N days
                 (also called a Donchian channel, after Richard Donchian)
    vote_1d    = share of voters that are in (0..1), on the last complete daily candle
No stoploss (-0.99 = off): the channel exit is this rule's stop.
"""
import numpy as np
from pandas import DataFrame

from freqtrade.strategy import IStrategy, informative

LOOKBACKS = (10, 20, 40, 80, 160)


def voter_in_market(close: np.ndarray, high: np.ndarray, low: np.ndarray, n: int) -> np.ndarray:
    """1.0 on days this voter holds the coin, 0.0 otherwise. A loop, because whether
    it is in today depends on whether it was in yesterday."""
    out = np.zeros(len(close))
    holding = False
    for i in range(n, len(close)):
        top_close = close[i - n + 1:i + 1].max()
        mid = (high[i - n + 1:i + 1].max() + low[i - n + 1:i + 1].min()) / 2
        if not holding and close[i] >= top_close:
            holding = True
        elif holding and close[i] < mid:
            holding = False
        out[i] = 1.0 if holding else 0.0
    return out


class BreakoutStrategy(IStrategy):
    INTERFACE_VERSION = 3
    timeframe = "1h"
    can_short = False
    # Freqtrade loads this many extra candles of EVERY timeframe before the first
    # signal, so 170 also means 170 days of daily candles: enough for the 160-day voter.
    startup_candle_count = 170

    stoploss = -0.99
    minimal_roi = {"0": 100}

    @informative("1d")
    def populate_indicators_1d(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        c, h, l = (dataframe[k].to_numpy(float) for k in ("close", "high", "low"))
        votes = [voter_in_market(c, h, l, n) for n in LOOKBACKS]
        dataframe["vote"] = np.mean(votes, axis=0)
        return dataframe

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[dataframe["vote_1d"] >= 0.5, "enter_long"] = 1
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[dataframe["vote_1d"] < 0.5, "exit_long"] = 1
        return dataframe
