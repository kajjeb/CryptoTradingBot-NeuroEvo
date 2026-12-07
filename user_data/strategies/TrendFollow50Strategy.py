"""
TrendFollow50Strategy.py - benchmark: hold a coin while it is above its 50-day average.

The simplest rule the research supports (report idea 11): trend-following across many
coins mostly helps by stepping aside during long crashes. If NeuroEvo can't beat this,
evolution isn't adding value.

Rule, checked once a day on the last COMPLETE daily candle:
    daily close > SMA50 of daily closes  -> hold (enter_long)
    daily close < SMA50                  -> cash (exit_long)

Why daily candles: a 50-day average on 1h candles needs 1200 candles, but Kraken's API
only serves the last 720 of any size. 720 daily candles is plenty for a 50-day average.
The bot still runs on 1h candles, so it acts within an hour of each daily close
(00:00 UTC = 19:00 or 20:00 in Quebec).

Abbreviations:
    SMA50           = Simple Moving Average of the last 50 daily closes (plain average)
    @informative    = Freqtrade decorator that also loads another timeframe (here 1d)
                      and merges it into the 1h table. It only shows a daily candle
                      after that day has closed, so the rule can't peek into the future.
    close_1d        = the daily close, as the decorator names it
No stoploss (-0.99 = off): the published rule exits only on the average.
"""
from pandas import DataFrame

from freqtrade.strategy import IStrategy, informative


class TrendFollow50Strategy(IStrategy):
    INTERFACE_VERSION = 3
    timeframe = "1h"
    can_short = False
    # Freqtrade loads this many extra candles of EVERY timeframe, so 60 also means
    # 60 days of daily candles: enough for the 50-day average.
    startup_candle_count = 60

    stoploss = -0.99
    minimal_roi = {"0": 100}
    sma_days = 50

    @informative("1d")
    def populate_indicators_1d(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe["sma50"] = dataframe["close"].rolling(self.sma_days).mean()
        return dataframe

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[dataframe["close_1d"] > dataframe["sma50_1d"], "enter_long"] = 1
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[dataframe["close_1d"] < dataframe["sma50_1d"], "exit_long"] = 1
        return dataframe
