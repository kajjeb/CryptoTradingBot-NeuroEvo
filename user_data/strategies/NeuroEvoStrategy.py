"""
NeuroEvoStrategy.py - Freqtrade strategy driven by an evolved 9-6-3 network.

Setup:
  1. Copy this file, features.py, neuro_engine.py and trader_weights.json
     into  user_data/strategies/
  2. Backtest:   freqtrade backtesting -s NeuroEvoStrategy -t 1h --timerange 20250101-
  3. Paper trade: freqtrade trade -s NeuroEvoStrategy --dry-run      (do this for weeks)

Signals match fitness.py: BUY -> enter_long, SELL -> exit_long, HOLD -> nothing.
Freqtrade fills on the next candle's open, so the evolver's "act next candle" rule matches.

Abbreviations used below:
    IStrategy          = Freqtrade's base class ("I" for Interface) every strategy inherits
    INTERFACE_VERSION  = which version of that interface this file follows (3 = current)
    long               = buy the coin and profit if it goes up (no shorting here)
    stoploss = -0.08   = Freqtrade sells automatically if a trade is down 8%
    minimal_roi        = ROI = Return On Investment; take-profit levels by trade age.
                         {"0": 100} means "+10000%", i.e. never: the network decides exits
    nn_                = prefix for columns produced for the neural network (nn)
    dry-run            = paper trading: real live prices, fake money, no orders sent
"""
import sys
from pathlib import Path

from pandas import DataFrame

from freqtrade.strategy import IStrategy

sys.path.insert(0, str(Path(__file__).parent))
from features import FEATURE_NAMES, compute_features  # noqa: E402
from neuro_engine import load_weights                 # noqa: E402

BUY, HOLD, SELL = 0, 1, 2


class NeuroEvoStrategy(IStrategy):
    INTERFACE_VERSION = 3
    timeframe = "1h"            # must match the candles you evolved on
    can_short = False
    startup_candle_count = 250  # enough history for the slowest feature

    # Safety rails the network can't override
    stoploss = -0.08
    minimal_roi = {"0": 100}    # effectively off - let the net decide exits
    trailing_stop = False

    def __init__(self, config: dict) -> None:
        super().__init__(config)
        path = Path(__file__).parent / "trader_weights.json"
        self.net, self.genome, meta = load_weights(str(path))
        assert meta.get("features", FEATURE_NAMES) == FEATURE_NAMES, "feature mismatch"

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        feats = compute_features(dataframe)
        for col in FEATURE_NAMES:
            dataframe[f"nn_{col}"] = feats[col]
        X = feats.fillna(0).to_numpy()
        dataframe["nn_action"] = self.net.act(self.genome, X)
        dataframe.loc[feats.isna().any(axis=1), "nn_action"] = HOLD   # warm-up period
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[dataframe["nn_action"] == BUY, "enter_long"] = 1
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[dataframe["nn_action"] == SELL, "exit_long"] = 1
        return dataframe
