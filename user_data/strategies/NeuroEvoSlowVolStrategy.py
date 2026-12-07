"""
NeuroEvoSlowVolStrategy.py - The slow daily vote (NeuroEvoSlowStrategy) with a
volatility-targeted stake: less money in a trade when the coin has been moving wildly.

Why (doc/step2-walk-forward-results.md, round 2): the vote's worst trades are the ones it
opens right after a volatility spike, which the 8% stoploss then closes at a loss. Sizing each
trade as

    stake = normal stake x min(1, VOL_TARGET / coin's 30-day volatility at entry)

cut those losses in the walk-forward (+40.0% vs +25.7%, max drawdown 37% vs 43%) while
leaving most trades at the full stake. It never stakes MORE than the normal stake.

Same signals, stoploss, cooldown and orders as NeuroEvoSlowStrategy (this class inherits all
of it); only the stake per trade changes. Not running as a paper bot: adding one needs Karl's go.

Matches neuroevo/stake_variants.py `voltarget`, except that Freqtrade lets money not used by
a smaller trade flow into later trades (stake_amount "unlimited"), where our backtest keeps it
in cash.

Abbreviations used below:
    vol30      = standard deviation of daily log returns over the last 30 days (a typical
                 day's move: 0.034 = 3.4%)
    VOL_TARGET = the vol30 at which a trade gets the full stake. 0.034 = median vol30 of the 9
                 coins over the training years (to 2025-04-28), the data the weights were
                 chosen on, so no later data is used
    stake      = here, the amount of money put into one trade
"""
import numpy as np
from pandas import DataFrame

from NeuroEvoSlowStrategy import NeuroEvoSlowStrategy

VOL_TARGET = 0.034


class NeuroEvoSlowVolStrategy(NeuroEvoSlowStrategy):

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe = super().populate_indicators(dataframe, metadata)
        dataframe["nn_vol30"] = np.log(dataframe["close"]).diff().rolling(30).std()
        return dataframe

    def custom_stake_amount(self, pair: str, current_time, current_rate: float,
                            proposed_stake: float, min_stake: float | None, max_stake: float,
                            leverage: float, entry_tag: str | None, side: str,
                            **kwargs) -> float:
        # The last analysed candle is the daily candle whose close gave the BUY signal.
        df, _ = self.dp.get_analyzed_dataframe(pair, self.timeframe)
        vol = float(df["nn_vol30"].iloc[-1]) if len(df) else float("nan")
        if not np.isfinite(vol) or vol <= 0:
            return proposed_stake
        stake = proposed_stake * min(1.0, VOL_TARGET / vol)
        return max(stake, min_stake or 0.0)    # Kraken refuses orders below its minimum
