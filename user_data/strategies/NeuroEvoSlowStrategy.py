"""
NeuroEvoSlowStrategy.py - Freqtrade strategy for the slow-input, once-a-day vote of 15 nets.

What it trades (see doc/step2-round3-results.md):
  - one decision per coin per day, on the last COMPLETE daily candle (00:00 UTC = 19:00 or
    20:00 in Quebec)
  - inputs from features_slow.py: days-to-months trends of the coin AND of Bitcoin
  - 15 evolved 9-6-3 nets vote; BUY or SELL only when more than half agree
  - 8% stoploss the nets can't override, then a 1-day pause for that coin (StoplossGuard)
  - limit orders that wait in the order book, to pay Kraken's 0.40% maker fee instead of 0.80%

Same rules as fitness.py with --candle-hours 24 --cooldown-hours 24, so Freqtrade's backtest
and ours can be compared (neuroevo/compare_with_freqtrade.py --inputs slow --timeframe 1d).

Separate from NeuroEvoStrategy.py on purpose: the running paper bot for the first net is not
touched, and this one gets its own paper bot.

Abbreviations used below:
    IStrategy          = Freqtrade's base class every strategy inherits ("I" for Interface)
    1d                 = daily candles. Kraken's API serves the last 720 candles of any size,
                         and 720 days is plenty for a 200-day average
    informative pair   = another coin's candles a strategy may read: here BTC, for the two
                         btc_ inputs every coin gets
    dp                 = Freqtrade's DataProvider: gives the candles of any listed pair
    StoplossGuard      = Freqtrade protection that locks a coin after a stoploss exit
    stop_duration_candles = how long the lock lasts, in candles (1 = one day here)
    nn_                = prefix of columns made for the neural network
    stake              = the currency the bot pays with (USD on Kraken, USDT on Binance)
"""
import sys
from pathlib import Path

import numpy as np
from pandas import DataFrame

from freqtrade.strategy import IStrategy

sys.path.insert(0, str(Path(__file__).parent))
from features_slow import SLOW_FEATURE_NAMES, WARMUP_DAYS, compute_slow_features  # noqa: E402
from neuro_engine import load_weights, vote                                          # noqa: E402

BUY, HOLD, SELL = 0, 1, 2


class NeuroEvoSlowStrategy(IStrategy):
    INTERFACE_VERSION = 3
    timeframe = "1d"                        # must match --candle-hours 24 used in evolution
    can_short = False
    startup_candle_count = WARMUP_DAYS + 20  # 200-day average plus a little margin

    stoploss = -0.08                        # same 8% as fitness.STOPLOSS
    minimal_roi = {"0": 100}                # off: the nets decide exits
    trailing_stop = False

    # Limit orders priced at the near side of the order book ("same" = our side), so the
    # order waits and pays the maker fee. If it hasn't filled in 6 hours it is cancelled
    # and that day's trade is skipped; the paper trade shows how often that happens.
    order_types = {"entry": "limit", "exit": "limit",
                   "stoploss": "market", "stoploss_on_exchange": False}
    unfilledtimeout = {"entry": 360, "exit": 360, "unit": "minutes"}

    @property
    def protections(self):
        # After a stoploss exit, no new buy of that coin for 1 daily candle (fitness.py
        # --cooldown-hours 24). Without it the nets could buy straight back in.
        return [{"method": "StoplossGuard", "lookback_period_candles": 1,
                 "trade_limit": 1, "stop_duration_candles": 1, "only_per_pair": True}]

    def __init__(self, config: dict) -> None:
        super().__init__(config)
        path = Path(__file__).parent / "trader_weights_slow.json"
        self.net, genome, meta = load_weights(str(path))
        assert meta.get("features") == SLOW_FEATURE_NAMES, "weights are not for the slow inputs"
        self.genomes = [np.array(g) for g in meta.get("vote_genomes", [genome])]

    def _btc_pair(self) -> str:
        return f"BTC/{self.config['stake_currency']}"

    def informative_pairs(self):
        return [(self._btc_pair(), self.timeframe)]

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        btc = self.dp.get_pair_dataframe(self._btc_pair(), self.timeframe)
        # BTC's close on each of this coin's dates (a missing day keeps the last known close)
        btc_close = (btc.set_index("date")["close"].reindex(dataframe["date"]).ffill()
                     .reset_index(drop=True))
        btc_close.index = dataframe.index
        feats = compute_slow_features(dataframe, btc_close)
        for col in SLOW_FEATURE_NAMES:
            dataframe[f"nn_{col}"] = feats[col]
        dataframe["nn_action"] = vote(self.net, self.genomes, feats.fillna(0).to_numpy())
        dataframe.loc[feats.isna().any(axis=1), "nn_action"] = HOLD   # warm-up period
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[dataframe["nn_action"] == BUY, "enter_long"] = 1
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[dataframe["nn_action"] == SELL, "exit_long"] = 1
        return dataframe
