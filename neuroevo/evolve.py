"""
evolve.py - Evolve ONE 9-6-3 trader that has to work on ALL coins at once.

Usage (run from the repository root):
    python neuroevo/evolve.py user_data/data/binance                  # every coin in the folder
    python neuroevo/evolve.py user_data/data/binance/BTC_USDT-1h.feather user_data/data/binance/ETH_USDT-1h.feather
    python neuroevo/evolve.py --synthetic                             # smoke test on random data

Get the data with Freqtrade (see doc/steam-deck-setup.md):
    freqtrade download-data -c config/config.example.json -c config/history-binance.json -t 1h --timerange 20221201-

How it avoids fooling itself:
    TRAIN    (first 60% of the dates): the GA evolves on it.
    VALIDATE (next 20%): after every generation, the best net is also scored here; we keep
             the one that does best on data it never trained on.
    TEST     (last 20%): looked at once, at the end, by report.py. Never used to choose.

Abbreviations used below:
    GA     = Genetic Algorithm (the evolution loop in neuro_engine.py)
    .h     = C header file: the same weights as a C array, for the ESP32
    OOS    = out-of-sample: data the GA did not train on
"""
import argparse
import time

import numpy as np

from fitness import KRAKEN_MAKER_FEE, KRAKEN_TAKER_FEE, STOPLOSS, backtest, score
from market_data import STRATEGY_DIR, load_coins, split_dates, synthetic_coins
from features import FEATURE_NAMES
from neuro_engine import GAConfig, Net, evolve, export_c_header, save_weights
from report import full_report

TOPOLOGY = [len(FEATURE_NAMES), 6, 3]   # 9-6-3, same as the ESP32 NeuroEvo library


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("data", nargs="*", help="folder(s) of *-1h.feather files, or single files")
    ap.add_argument("--synthetic", action="store_true")
    ap.add_argument("--generations", type=int, default=80)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--fee", type=float, default=KRAKEN_TAKER_FEE)
    ap.add_argument("--piece-days", type=int, default=90,
                    help="score every coin on pieces of this many days (0 = whole period)")
    ap.add_argument("--pop", type=int, default=60, help="population size")
    ap.add_argument("--candle-hours", type=int, default=1,
                    help="merge 1h candles into longer ones: 4 = 4h, 24 = daily")
    ap.add_argument("--stoploss", type=float, default=STOPLOSS, help="0 = off")
    # Default output goes straight into the strategy folder, where Freqtrade reads it.
    ap.add_argument("--out", default=str(STRATEGY_DIR / "trader_weights.json"))
    args = ap.parse_args()
    if not args.data and not args.synthetic:
        ap.error("give a data folder / files, or --synthetic")

    coins = synthetic_coins() if args.synthetic else load_coins(args.data, args.candle_hours)
    splits = split_dates(coins)
    print(f"{len(coins)} coins: {', '.join(c.name for c in coins)}")
    for name, (a, b) in splits.items():
        print(f"  {name:9s} {a:%Y-%m-%d %H:%M} -> {b:%Y-%m-%d %H:%M} UTC"
              f"   (Freqtrade --timerange {a:%Y%m%d}-{b:%Y%m%d})")
    train = [c.window(*splits["train"]) for c in coins]
    validate = [c.window(*splits["validate"]) for c in coins]

    net = Net(TOPOLOGY)
    print(f"genome size: {net.genome_size} floats, fee {args.fee:.2%}/side, stoploss {args.stoploss:.0%}")

    def fitness_on(period):
        return lambda g: score([backtest(net.act(g, c.X), c.o, c.h, c.l, c.c, args.fee, args.stoploss, c.hours)
                                for c in period], args.piece_days)

    train_fit, val_fit = fitness_on(train), fitness_on(validate)
    best = {"g": None, "val": -np.inf, "gen": -1}

    def check_validation(gen, champion):
        v = val_fit(champion)
        if v > best["val"]:
            best.update(g=champion.copy(), val=v, gen=gen)

    t0 = time.time()
    evolve(net, train_fit, GAConfig(pop_size=args.pop, generations=args.generations, seed=args.seed),
           on_generation=check_validation)
    print(f"evolved in {time.time() - t0:.0f} s; picked generation {best['gen']} "
          f"(train score {train_fit(best['g']):+.3f}, validation score {best['val']:+.3f})")

    for fee in (args.fee, KRAKEN_MAKER_FEE) if args.fee != KRAKEN_MAKER_FEE else (args.fee,):
        print(f"\n## Results at {fee:.2%} fee\n")
        print(full_report(net, best["g"], coins, fee, args.stoploss))

    save_weights(args.out, net, best["g"], {"features": FEATURE_NAMES, "fee": args.fee,
                                            "stoploss": args.stoploss,
                                            "coins": [c.name for c in coins],
                                            "picked_generation": best["gen"],
                                            "validation_score": best["val"]})
    export_c_header(args.out.replace(".json", ".h"), net, best["g"])
    print(f"\nsaved {args.out} and {args.out.replace('.json', '.h')}")


if __name__ == "__main__":
    main()
