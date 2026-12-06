"""
evolve.py - Train a 9-6-3 trader with neuroevolution and walk-forward validation.

Usage (run from the repository root):
    python neuroevo/evolve.py user_data/data/binance/BTC_USDT-1h.feather
    python neuroevo/evolve.py data.csv      # CSV with date,open,high,low,close,volume
    python neuroevo/evolve.py --synthetic   # smoke test on random data

Get real data with Freqtrade (see doc/steam-deck-setup.md):
    freqtrade download-data -c config/config.example.json -c config/history-binance.json -t 1h --timerange 20221201-

Abbreviations used below:
    GA       = Genetic Algorithm (the evolution loop in neuro_engine.py)
    CSV      = Comma-Separated Values (plain-text table)
    .feather = the fast binary table format Freqtrade saves candles in
    lr       = log returns, log(close[t] / close[t-1])
    X        = the feature matrix: one row per candle, one column per network input

Splits the data into TRAIN (evolve) / VALIDATE (pick the best generation's net) /
TEST (touched once, at the end). If TEST looks much worse than TRAIN, the net overfit.
"""
import argparse
import sys

import numpy as np
import pandas as pd
from pathlib import Path

# features.py and neuro_engine.py live next to the Freqtrade strategy, because
# Freqtrade needs them at trading time. Add that folder to Python's import path
# so the evolver uses the very same files (one copy, no drift).
REPO_ROOT = Path(__file__).resolve().parent.parent
STRATEGY_DIR = REPO_ROOT / "user_data" / "strategies"
sys.path.insert(0, str(STRATEGY_DIR))

from features import FEATURE_NAMES, compute_features  # noqa: E402  (import after the path fix above)
from fitness import backtest, score
from neuro_engine import GAConfig, Net, evolve, export_c_header, save_weights  # noqa: E402

TOPOLOGY = [len(FEATURE_NAMES), 6, 3]   # 9-6-3, same as the Bobiverse probes


def load(args) -> pd.DataFrame:
    if args.synthetic:
        rng = np.random.default_rng(0)
        n = 6000
        # random walk with slow regime-switching drift so there's *something* to find
        drift = np.repeat(rng.choice([-4e-4, 0, 4e-4], n // 200 + 1), 200)[:n]
        r = drift + rng.normal(0, 0.008, n)
        close = 20000 * np.exp(np.cumsum(r))
        return pd.DataFrame({"open": close, "high": close * 1.002, "low": close * 0.998,
                             "close": close, "volume": rng.lognormal(10, 0.5, n)})
    df = pd.read_feather(args.data) if args.data.endswith(".feather") else pd.read_csv(args.data)
    return df.rename(columns=str.lower)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("data", nargs="?")
    ap.add_argument("--synthetic", action="store_true")
    ap.add_argument("--generations", type=int, default=80)
    ap.add_argument("--fee", type=float, default=0.001)
    # Default output goes straight into the strategy folder, where Freqtrade reads it.
    ap.add_argument("--out", default=str(STRATEGY_DIR / "trader_weights.json"))
    args = ap.parse_args()
    if not args.data and not args.synthetic:
        sys.exit("give a CSV path or --synthetic")

    df = load(args)
    X = compute_features(df).to_numpy()
    lr = np.log(df["close"]).diff().to_numpy()
    ok = ~np.isnan(X).any(axis=1) & ~np.isnan(lr)
    X, lr = X[ok], lr[ok]

    n = len(X)
    a, b = int(n * 0.6), int(n * 0.8)
    splits = {"train": slice(0, a), "validate": slice(a, b), "test": slice(b, n)}
    print(f"{n} candles  ->  train {a} / validate {b - a} / test {n - b}")
    if "date" in df.columns:
        # Print the calendar dates of each split, so Freqtrade can be run on the same period.
        dates = df["date"][ok].reset_index(drop=True)
        for name, sl in splits.items():
            d = dates[sl]
            print(f"  {name:9s} {d.iloc[0]:%Y-%m-%d %H:%M} -> {d.iloc[-1]:%Y-%m-%d %H:%M} UTC"
                  f"   (Freqtrade --timerange {d.iloc[0]:%Y%m%d}-{d.iloc[-1] + pd.Timedelta(days=1):%Y%m%d})")

    net = Net(TOPOLOGY)
    print(f"genome size: {net.genome_size} floats")

    def fit_on(sl):
        return lambda g: score(backtest(net.act(g, X[sl]), lr[sl], args.fee))

    # Evolve on TRAIN; keep the champion that also scores best on VALIDATE.
    train_fit, val_fit = fit_on(splits["train"]), fit_on(splits["validate"])
    best = {"g": None, "val": -np.inf}

    def check_validation(gen, champion):
        v = val_fit(champion)
        if v > best["val"]:
            best["g"], best["val"], best["gen"] = champion.copy(), v, gen

    cfg = GAConfig(generations=args.generations)
    evolve(net, train_fit, cfg, on_generation=check_validation)
    print(f"picked generation {best['gen']} champion (validation score {best['val']:+.3f})")

    print("\n--- results (long/flat, fee {:.2%}/side) ---".format(args.fee))
    report = {}
    for name, sl in splits.items():
        st = backtest(net.act(best["g"], X[sl]), lr[sl], args.fee)
        report[name] = st
        print(f"{name:9s} return {st['total_return']:+7.1%}  buy&hold {st['buy_hold']:+7.1%}  "
              f"maxDD {st['max_drawdown']:5.1%}  trades {st['n_trades']:4d}  "
              f"in-market {st['time_in_market']:4.0%}")

    gap = report["train"]["total_return"] - report["test"]["total_return"]
    if gap > 0.25:
        print("\n⚠  Big train→test gap: likely overfit. Try fewer hidden neurons, "
              "fewer generations, or more data.")

    save_weights(args.out, net, best["g"], {"features": FEATURE_NAMES, "fee": args.fee,
                                            "report": report})
    export_c_header(args.out.replace(".json", ".h"), net, best["g"])
    print(f"\nsaved {args.out} and {args.out.replace('.json', '.h')}")


if __name__ == "__main__":
    main()
