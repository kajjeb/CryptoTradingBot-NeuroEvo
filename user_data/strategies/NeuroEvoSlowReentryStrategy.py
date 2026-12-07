"""
NeuroEvoSlowReentryStrategy.py - The slow daily vote (NeuroEvoSlowStrategy) with one extra
rule: after a coin has been sold (by the nets or by the stoploss), it may be bought again only
on a day whose close is above the coin's highest close of the previous 20 days.

Why (doc/step2-new-data-results.md, round 8, trial 50): the vote's losses in sideways markets
come from selling and buying back inside a range. A new 20-day high is rare inside a range but
happens early in every real rally. On all five test sets (2019-22, unseen coins, dead coins,
2024-26) it passed its pre-registered bar: fewer round trips (-27% to -42%), lower max
drawdown everywhere, a better worst 4-month piece on unseen coins, and more return than the
plain vote in 3 of 5 sets.

Same signals, stoploss, cooldown and orders as NeuroEvoSlowStrategy (inherited); the first
buy of each coin is unchanged. Not a paper bot yet: adding one needs Karl's go.

Abbreviations used below:
    hi20       = highest daily close of the 20 days BEFORE the current one
    Trade      = Freqtrade's record of a trade (open or closed) in its database
"""
from pandas import DataFrame

from freqtrade.persistence import Trade

from NeuroEvoSlowStrategy import NeuroEvoSlowStrategy

REENTRY_DAYS = 20            # fixed before testing (trial 50)


class NeuroEvoSlowReentryStrategy(NeuroEvoSlowStrategy):

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe = super().populate_indicators(dataframe, metadata)
        dataframe["nn_hi20"] = dataframe["close"].shift(1).rolling(REENTRY_DAYS).max()
        return dataframe

    def confirm_trade_entry(self, pair: str, order_type: str, amount: float, rate: float,
                            time_in_force: str, current_time, entry_tag: str | None, side: str,
                            **kwargs) -> bool:
        if not Trade.get_trades_proxy(pair=pair, is_open=False):
            return True                       # first buy of this coin: no extra rule
        # The last analysed candle is the daily candle whose close gave the BUY signal.
        df, _ = self.dp.get_analyzed_dataframe(pair, self.timeframe)
        if not len(df):
            return False
        last = df.iloc[-1]
        return bool(last["close"] > last["nn_hi20"])
