"""
compare_with_freqtrade.py - Does Freqtrade's backtest agree with our own fitness.py?

The genetic algorithm judges every network with fitness.py, a fast, simplified
backtest. Freqtrade has its own, much more detailed backtest engine. If the two
disagree a lot, the GA is optimising the wrong thing, so we check them side by side.

Usage (from the repository root, after a Freqtrade backtest of ONE pair):
    freqtrade backtesting -c config/config.example.json -c config/history-binance.json -c config/compare-single-pair.json \
        -c config/no-stoploss.json -s NeuroEvoStrategy --fee 0.001 \
        -p BTC/USDT --timerange 20251016-
    python neuroevo/compare_with_freqtrade.py --pair BTC/USDT --timerange 20251016-

It prints both results and how many entry times are the same in both.

Abbreviations used below:
    FT       = Freqtrade
    GA       = Genetic Algorithm
    lr       = log returns, log(close[t] / close[t-1])
    X        = feature matrix (one row per candle, 9 network inputs per row)
    UTC      = Coordinated Universal Time (all exchange timestamps use it)
    DD       = drawdown, the drop from a previous peak
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
STRATEGY_DIR = REPO_ROOT / "user_data" / "strategies"
sys.path.insert(0, str(STRATEGY_DIR))

from features import compute_features  # noqa: E402  (import after the path fix above)
from fitness import BUY, SELL, backtest, positions_from_actions  # noqa: E402
from neuro_engine import load_weights  # noqa: E402


def parse_timerange(text: str):
    """'20251016-20260101' -> (start, end) as UTC timestamps; an empty side means 'open'."""
    start_txt, _, end_txt = text.partition("-")
    start = pd.Timestamp(start_txt, tz="UTC") if start_txt else None
    end = pd.Timestamp(end_txt, tz="UTC") if end_txt else None
    return start, end


def load_freqtrade_result(results_dir: Path, strategy: str, pair: str):
    """Read the most recent Freqtrade backtest result (the .zip file it saves)."""
    from freqtrade.data.btanalysis import load_backtest_data, load_backtest_stats

    stats = load_backtest_stats(results_dir)
    st = stats["strategy"][strategy]
    trades = load_backtest_data(results_dir, strategy)
    trades = trades[trades["pair"] == pair]
    return st, trades


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pair", default="BTC/USDT")
    ap.add_argument("--exchange", default="binance")
    ap.add_argument("--timeframe", default="1h")
    ap.add_argument("--timerange", required=True, help="same value you gave Freqtrade")
    ap.add_argument("--fee", type=float, default=0.001)
    ap.add_argument("--weights", default=str(STRATEGY_DIR / "trader_weights.json"))
    ap.add_argument("--results", default=str(REPO_ROOT / "user_data" / "backtest_results"))
    ap.add_argument("--strategy", default="NeuroEvoStrategy")
    args = ap.parse_args()

    # 1) Our own fitness.py backtest on the same candles --------------------------
    data_file = (REPO_ROOT / "user_data" / "data" / args.exchange /
                 f"{args.pair.replace('/', '_')}-{args.timeframe}.feather")
    df = pd.read_feather(data_file)
    net, genome, _meta = load_weights(args.weights)

    feats = compute_features(df)
    X = feats.fillna(0).to_numpy()
    actions = net.act(genome, X)
    actions[feats.isna().any(axis=1).to_numpy()] = 1     # HOLD during warm-up, like the strategy
    lr = np.log(df["close"]).diff().fillna(0).to_numpy()

    start, end = parse_timerange(args.timerange)
    keep = np.ones(len(df), dtype=bool)
    if start is not None:
        keep &= (df["date"] >= start).to_numpy()
    if end is not None:
        keep &= (df["date"] < end).to_numpy()
    ours = backtest(actions[keep], lr[keep], args.fee)

    # Entry times in fitness.py: the candle where "held" switches from 0 to 1.
    pos = positions_from_actions(actions[keep])
    held = np.concatenate([[0.0], pos[:-1]])
    entries_idx = np.where(np.diff(np.concatenate([[0.0], held])) > 0)[0]
    our_entries = set(df["date"][keep].iloc[entries_idx])

    # 2) Freqtrade's result -------------------------------------------------------
    ft, ft_trades = load_freqtrade_result(Path(args.results), args.strategy, args.pair)
    ft_entries = set(pd.to_datetime(ft_trades["open_date"], utc=True))
    exit_reasons = ft_trades["exit_reason"].value_counts().to_dict()

    # 3) Side by side ---------------------------------------------------------------
    print(f"\n{args.pair}  {args.timerange}  fee {args.fee:.2%}/side\n")
    print(f"{'':28s}{'fitness.py':>14s}{'Freqtrade':>14s}")
    print(f"{'total return':28s}{ours['total_return']:>+14.1%}{ft['profit_total']:>+14.1%}")
    print(f"{'buy & hold (market change)':28s}{ours['buy_hold']:>+14.1%}{ft['market_change']:>+14.1%}")
    print(f"{'max drawdown':28s}{ours['max_drawdown']:>14.1%}{ft['max_drawdown_account']:>14.1%}")
    print(f"{'round-trip trades':28s}{len(our_entries):>14d}{ft['total_trades']:>14d}")
    print(f"{'time in market':28s}{ours['time_in_market']:>14.0%}"
          f"{ft_trades['trade_duration'].sum() * 60 / max(keep.sum() * 3600, 1):>14.0%}")
    same = len(our_entries & ft_entries)
    print(f"\nentry times found in both: {same} of {len(our_entries)} (fitness.py) "
          f"/ {len(ft_entries)} (Freqtrade)")
    print(f"Freqtrade exit reasons: {exit_reasons}")
    print("\nNote: fitness.py counts each buy and each sell as one 'trade' (n_trades = "
          f"{ours['n_trades']}); the table shows round trips (buy + sell) for both.")


if __name__ == "__main__":
    main()
