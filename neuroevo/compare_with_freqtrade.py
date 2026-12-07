"""
compare_with_freqtrade.py - Does Freqtrade's backtest agree with our own fitness.py?

The genetic algorithm judges every network with fitness.py, a fast, simplified
backtest. Freqtrade has its own, much more detailed backtest engine. If the two
disagree a lot, the GA is optimising the wrong thing, so we check them side by side.

Usage (from the repository root, after a Freqtrade backtest of ONE pair):
    freqtrade backtesting -c config/config.example.json -c config/history-binance.json -c config/compare-single-pair.json \
        -c config/no-stoploss.json -s NeuroEvoStrategy --fee 0.008 \
        -p BTC/USDT --timerange 20251016-
    python neuroevo/compare_with_freqtrade.py --pair BTC/USDT --timerange 20251016- --stoploss 0

Leave out no-stoploss.json and --stoploss 0 to compare WITH the 8% stoploss: fitness.py
now models it too, so both columns should agree in that case as well.

It prints both results and how many entry times are the same in both.

Abbreviations used below:
    FT       = Freqtrade
    GA       = Genetic Algorithm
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
from features_slow import compute_slow_features  # noqa: E402
from fitness import KRAKEN_TAKER_FEE, STOPLOSS, _simulate, backtest  # noqa: E402
from neuro_engine import load_weights, vote  # noqa: E402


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
    ap.add_argument("--fee", type=float, default=KRAKEN_TAKER_FEE)
    ap.add_argument("--stoploss", type=float, default=STOPLOSS, help="0 = off (with no-stoploss.json)")
    ap.add_argument("--weights", default=None,
                    help="default: trader_weights.json, or trader_weights_slow.json with --inputs slow")
    ap.add_argument("--results", default=str(REPO_ROOT / "user_data" / "backtest_results"))
    ap.add_argument("--strategy", default="NeuroEvoStrategy")
    ap.add_argument("--inputs", choices=["fast", "slow"], default="fast",
                    help="slow = features_slow.py + vote (NeuroEvoSlowStrategy)")
    ap.add_argument("--cooldown-hours", type=float, default=0.0,
                    help="pause after a stoploss; 24 for NeuroEvoSlowStrategy")
    args = ap.parse_args()
    candle_hours = pd.Timedelta(args.timeframe.replace("d", "D")).total_seconds() / 3600
    if args.weights is None:
        args.weights = str(STRATEGY_DIR / ("trader_weights_slow.json" if args.inputs == "slow"
                                           else "trader_weights.json"))

    # 1) Our own fitness.py backtest on the same candles --------------------------
    data_file = (REPO_ROOT / "user_data" / "data" / args.exchange /
                 f"{args.pair.replace('/', '_')}-{args.timeframe}.feather")
    df = pd.read_feather(data_file)
    net, genome, meta = load_weights(args.weights)
    genomes = [np.array(g) for g in meta.get("vote_genomes", [])]

    if args.inputs == "slow":   # needs BTC's candles too, like the strategy's informative pair
        stake = args.pair.split("/")[1]
        btc = pd.read_feather(data_file.with_name(f"BTC_{stake}-{args.timeframe}.feather"))
        btc_close = (btc.set_index("date")["close"].reindex(df["date"]).ffill()
                     .reset_index(drop=True))
        feats = compute_slow_features(df, btc_close)
    else:
        feats = compute_features(df)
    X = feats.fillna(0).to_numpy()
    actions = vote(net, genomes, X) if genomes else net.act(genome, X)
    actions[feats.isna().any(axis=1).to_numpy()] = 1     # HOLD during warm-up, like the strategy

    start, end = parse_timerange(args.timerange)
    keep = np.ones(len(df), dtype=bool)
    if start is not None:
        keep &= (df["date"] >= start).to_numpy()
    if end is not None:
        keep &= (df["date"] < end).to_numpy()
    d = df[keep].reset_index(drop=True)
    ohlc = [d[k].to_numpy(float) for k in ("open", "high", "low", "close")]
    ours = backtest(actions[keep], *ohlc, args.fee, args.stoploss, candle_hours,
                    args.cooldown_hours)

    # Entry times in fitness.py: the first held candle of each trade, whose open is where
    # Freqtrade logs its entry. (A re-entry right after a stoploss exit keeps held at 1, so
    # it is missing from this set; the round-trip count below still includes it.)
    sl = args.stoploss if args.stoploss > 0 else 1.0
    _, held, _, _ = _simulate(actions[keep].astype(np.int64), *ohlc, np.log1p(-args.fee), sl,
                              int(round(args.cooldown_hours / candle_hours)))
    starts = np.where(np.diff(np.concatenate([[0.0], held])) > 0)[0]
    our_entries = set(d["date"].iloc[starts])

    # 2) Freqtrade's result -------------------------------------------------------
    ft, ft_trades = load_freqtrade_result(Path(args.results), args.strategy, args.pair)
    ft_entries = set(pd.to_datetime(ft_trades["open_date"], utc=True))
    exit_reasons = ft_trades["exit_reason"].value_counts().to_dict()

    # 3) Side by side ---------------------------------------------------------------
    print(f"\n{args.pair}  {args.timerange}  fee {args.fee:.2%}/side\n")
    print(f"{'':28s}{'fitness.py':>14s}{'Freqtrade':>14s}")
    print(f"{'total return':28s}{ours['total_return']:>+14.1%}{ft['profit_total']:>+14.1%}")
    print(f"{'buy & hold (market change)':28s}{ours['buy_hold']:>+14.1%}{ft['market_change']:>+14.1%}")
    # Freqtrade's figure here only counts closed trades; fitness.py follows the account while a
    # trade is open, so ours can be bigger. Freqtrade's wallet-based number (in its own
    # summary) is the one to compare with.
    print(f"{'max drawdown':28s}{ours['max_drawdown']:>14.1%}{ft['max_drawdown_account']:>14.1%}")
    print(f"{'round-trip trades':28s}{ours['round_trips']:>14d}{ft['total_trades']:>14d}")
    print(f"{'stoploss exits':28s}{ours['stop_exits']:>14d}"
          f"{int((ft_trades['exit_reason'] == 'stop_loss').sum()):>14d}")
    print(f"{'time in market':28s}{ours['time_in_market']:>14.0%}"
          f"{ft_trades['trade_duration'].sum() / max(keep.sum() * candle_hours * 60, 1):>14.0%}")
    same = len(our_entries & ft_entries)
    print(f"\nentry times found in both: {same} of {len(our_entries)} (fitness.py) "
          f"/ {len(ft_entries)} (Freqtrade)")
    print(f"Freqtrade exit reasons: {exit_reasons}")


if __name__ == "__main__":
    main()
