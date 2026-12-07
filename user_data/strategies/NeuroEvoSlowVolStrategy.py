"""
NeuroEvoSlowVolStrategy.py - The slow daily vote (NeuroEvoSlowStrategy) with a
volatility-targeted stake: less money in a trade when the coin has been moving wildly.

Why (doc/step2-walk-forward-results.md, round 2): the vote's worst trades are the ones it
opens right after a volatility spike, which the 8% stoploss then closes at a loss. Sizing each
trade as

    stake = normal stake x min(1, VOL_TARGET / coin's 30-day volatility at entry)

cut those losses in the walk-forward (+40.0% vs +25.7%, max drawdown 37% vs 43%) while
leaving most trades at the full stake. It never stakes MORE than the normal stake.

It also keeps a position at least MIN_HOLD_DAYS after a buy, and stays out at least as long
after a SELL signal (the stoploss still fires at any time). Short in-and-out flips were mostly
noise that paid two fees; with both rules the walk-forward made +45.7% (Sharpe 0.66, max
drawdown 35%, 213 round trips instead of 269).

Caveat (doc/step2-new-data-results.md): on 2019-2022 archive data, mostly a bull market, both
rules cut the plain vote's return by about 40%. They suit falling markets, not all markets, so
this is a variant to watch, not a replacement for NeuroEvoSlowStrategy.

Same signals, stoploss, cooldown and orders as NeuroEvoSlowStrategy (this class inherits all
of it); only the stake per trade and the minimum hold change. Not running as a paper bot: adding one needs Karl's go.

Matches neuroevo/stake_variants.py `minhold`, except that Freqtrade lets money not used by
a smaller trade flow into later trades (stake_amount "unlimited"), where our backtest keeps it
in cash.

Abbreviations used below:
    vol30      = standard deviation of daily log returns over the last 30 days (a typical
                 day's move: 0.034 = 3.4%)
    VOL_TARGET = the vol30 at which a trade gets the full stake. 0.034 = median vol30 of the 9
                 coins over the training years (to 2025-04-28), the data the weights were
                 chosen on, so no later data is used
    stake      = here, the amount of money put into one trade
    exit_signal = Freqtrade's name for an exit caused by the strategy's SELL (not the stoploss)
"""
from datetime import timedelta

import numpy as np
from pandas import DataFrame

from freqtrade.persistence import Trade

from NeuroEvoSlowStrategy import NeuroEvoSlowStrategy

VOL_TARGET = 0.034
MIN_HOLD_DAYS = 7            # fixed before testing; fitness.backtest(min_hold_hours=7 * 24)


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

    def confirm_trade_exit(self, pair: str, trade, order_type: str, amount: float, rate: float,
                           time_in_force: str, exit_reason: str, current_time, **kwargs) -> bool:
        # A SELL from the nets is ignored until the trade is MIN_HOLD_DAYS old.
        if exit_reason == "exit_signal":
            return current_time - trade.open_date_utc >= timedelta(days=MIN_HOLD_DAYS)
        return True

    def confirm_trade_entry(self, pair: str, order_type: str, amount: float, rate: float,
                            time_in_force: str, current_time, entry_tag: str | None, side: str,
                            **kwargs) -> bool:
        # No new buy until MIN_HOLD_DAYS after this coin's last exit on a SELL signal.
        closed = [t for t in Trade.get_trades_proxy(pair=pair, is_open=False) if t.close_date_utc]
        if not closed:
            return True
        last = max(closed, key=lambda t: t.close_date_utc)
        if last.exit_reason == "exit_signal":
            return current_time - last.close_date_utc >= timedelta(days=MIN_HOLD_DAYS)
        return True
