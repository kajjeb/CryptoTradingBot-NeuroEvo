"""
BuyAndHoldStrategy.py - benchmark: buy every coin once, never sell.

With 9 coins and max_open_trades = 9, Freqtrade gives each coin 1/9 of the wallet,
so this one bot is BOTH benchmarks at once:
  - buy & hold per coin    = each open trade's own profit
  - equal-weight basket    = the bot's total profit (never rebalanced: winners grow
                             their share, which is what "buy and hold" really means)

Why no stoploss: buy & hold means riding out every crash. Freqtrade insists on a
stoploss value, so -0.99 (sell only after a 99% drop) switches it off in practice.
The 8% stoploss rule of the project applies to the NeuroEvo bot, not to benchmarks.

Abbreviations: see NeuroEvoStrategy.py (IStrategy, ROI, stake) and doc/glossary.md.
"""
from pandas import DataFrame

from freqtrade.strategy import IStrategy


class BuyAndHoldStrategy(IStrategy):
    INTERFACE_VERSION = 3
    timeframe = "1h"
    can_short = False
    startup_candle_count = 1

    stoploss = -0.99            # effectively off, see above
    minimal_roi = {"0": 100}    # never take profit
    use_exit_signal = False     # never sell on a signal either

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        # "Buy" on every candle: Freqtrade only opens a trade if the coin has none,
        # so in practice this buys once at start-up and then does nothing.
        dataframe["enter_long"] = 1
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        return dataframe
