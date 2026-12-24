"""
lookahead_check.py - Does anything in our backtest peek at the future?

Method: pick a moment in history, scramble every price FROM it onwards (or cut the data off there),
and run inputs, nets and simulator again. Everything BEFORE that moment must come out exactly
the same. If anything differs, some calculation used a price it could not have known yet, and
every result made with it is too good.

Usage (from the repository root; run before each re-evolution):
    python neuroevo/lookahead_check.py user_data/data/binance
    python neuroevo/lookahead_check.py user_data/data/binance --weights path/to/weights.json
Exit code 0 = passed, 1 = a leak was found.

The check also tests itself: it plants a deliberate leak (one input that reads tomorrow's
price) and must catch it, otherwise "passed" would mean nothing.

Abbreviations used below:
    cut        = the moment from which prices are scrambled or removed
    lookahead  = using information from the future (also called "leakage")
    hi20       = the 20-day-high filter of the re-entry bot (NeuroEvoSlowReentryStrategy)
    X          = the network inputs, one row per candle
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from daily_series import load_model
from fitness import KRAKEN_MAKER_FEE, backtest
from market_data import STRATEGY_DIR, make_coin, read_candles

PRICES = ["open", "high", "low", "close", "volume"]


def run(frames: dict, model: dict, leak: bool) -> dict:
    """{coin: DataFrame of inputs, actions and simulator output, one row per candle}."""
    btc = next((df for name, df in frames.items() if name.startswith("BTC/")), None)
    out = {}
    for name, df in frames.items():
        coin = make_coin(name, df, model["hours"], model["inputs"],
                         btc if model["inputs"] == "slow" else None)
        X = coin.X.copy()
        close = pd.Series(coin.c)
        if leak:                                      # the planted bug: tomorrow's move
            X[:, 0] = np.tanh(np.log(close.shift(-1) / close).fillna(0).to_numpy() * 100)
        actions = model["act"](X)
        hi20 = (close > close.shift(1).rolling(20).max()).to_numpy()
        table = pd.DataFrame(X, index=coin.date).add_prefix("input_")
        table["action"] = actions
        for label, ok in (("vote", None), ("reentry", hi20)):
            st = backtest(actions, coin.o, coin.h, coin.l, coin.c, KRAKEN_MAKER_FEE,
                          model["stoploss"], coin.hours, model["cooldown"], reentry_ok=ok)
            table[f"held_{label}"] = st["held"]
            table[f"return_{label}"] = st["strat"]
        out[name] = table
    return out


def differences(frames: dict, base: dict, model: dict, leak: bool, cuts, rng) -> list[str]:
    """Every place where changing the future changed the past."""
    found = []
    for cut in cuts:
        for how in ("scrambled", "removed"):
            bad = {}
            for name, df in frames.items():
                later = df["date"] >= cut
                if how == "removed":
                    bad[name] = df[~later].reset_index(drop=True)
                else:                                 # each later value x 0.2 to x 5
                    df = df.copy()
                    df[PRICES] = df[PRICES].astype(float)
                    factor = np.exp(rng.uniform(np.log(0.2), np.log(5), (int(later.sum()), len(PRICES))))
                    df.loc[later, PRICES] = df.loc[later, PRICES].to_numpy() * factor
                    bad[name] = df
            new = run(bad, model, leak)
            for name, table in base.items():
                a = table[table.index < cut]
                if not len(a):
                    continue
                b = new[name][new[name].index < cut]
                if a.shape != b.shape or not a.index.equals(b.index):
                    found.append(f"{name}, cut {cut:%Y-%m-%d} {how}: different candles")
                    continue
                same = np.isclose(a.to_numpy(float), b.to_numpy(float), rtol=0, atol=1e-9, equal_nan=True)
                if how == "removed":
                    # The simulator never buys on the very last candle of the data, so on the
                    # last candle before the cut only the inputs and the signal must match.
                    same[-1, a.columns.str.startswith(("held_", "return_"))] = True
                if not same.all():
                    cols = ", ".join(a.columns[~same.all(axis=0)][:4])
                    found.append(f"{name}, cut {cut:%Y-%m-%d} {how}: {cols}")
    return found


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("data", nargs="+", help="folder(s) of *-1h.feather files")
    ap.add_argument("--weights", default=str(STRATEGY_DIR / "trader_weights_slow.json"))
    ap.add_argument("--cuts", type=int, default=20, help="how many moments to test")
    args = ap.parse_args()

    model = load_model(args.weights)
    files = []
    for p in map(Path, args.data):
        files += sorted(p.glob("*-1h.feather")) if p.is_dir() else [p]
    frames = {f.name.split("-")[0].replace("_", "/"): read_candles(f, model["hours"]) for f in files}
    base = run(frames, model, leak=False)
    dates = pd.DatetimeIndex(sorted(set().union(*(t.index for t in base.values()))))
    if len(dates) < 10:
        sys.exit("not enough candles after the warm-up to test")
    # Spread the cuts evenly over the usable history.
    cuts = dates[np.unique(np.linspace(len(dates) * 0.1, len(dates) - 2, args.cuts).astype(int))]
    rng = np.random.default_rng(0)

    found = differences(frames, base, model, False, cuts, rng)
    caught = differences(frames, run(frames, model, leak=True), model, True, cuts, rng)
    print(f"{len(frames)} coins, {len(cuts)} cut points, weights {model['sha']}")
    if not caught:
        print("BROKEN CHECK: the planted leak was not caught, so this result means nothing")
        sys.exit(1)
    if found:
        print(f"FAILED: the past changed when the future changed ({len(found)} places):")
        print("\n".join("  " + line for line in found[:20]))
        sys.exit(1)
    print(f"PASSED: nothing before a cut changed (the planted leak was caught in {len(caught)} places)")


if __name__ == "__main__":
    main()
