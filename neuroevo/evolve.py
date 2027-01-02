"""
evolve.py - Evolve ONE 9-6-3 trader that has to work on ALL coins at once.

Usage (run from the repository root):
    python neuroevo/evolve.py user_data/data/binance                  # every coin in the folder
    python neuroevo/evolve.py user_data/data/binance/BTC_USDT-1h.feather user_data/data/binance/ETH_USDT-1h.feather
    python neuroevo/evolve.py --synthetic                             # smoke test on random data
    python neuroevo/evolve.py user_data/data/binance --candle-hours 4 --seeds 5 --cooldown-hours 24
    python neuroevo/evolve.py user_data/data/binance --end 2026-12-07      # ignore later candles

The result is saved as a candidate (user_data/candidate.json and .h). The weights the paper bots
trade with, in user_data/strategies/, only change if --out names them.

Every run also saves each candidate's result for every day in results/daily/ (--daily ""
turns that off). Those files are needed later to measure how much of a good result was luck.

Get the data with Freqtrade (see doc/steam-deck-setup.md):
    freqtrade download-data -c config/config.example.json -c config/history-binance.json -t 1h --timerange 20221201-

How it avoids fooling itself:
    TRAIN    (first 60% of the dates): the GA evolves on it.
    VALIDATE (next 20%): after every generation, the best net is also scored here; we keep
             the one that does best on data it never trained on.
    TEST     (last 20%): looked at once, at the end, by report.py. Never used to choose.
    --seeds N: evolve N times from different random starts. If the results disagree a lot,
             what the GA found is luck. All N champions then vote (neuro_engine.vote).

Abbreviations used below:
    GA     = Genetic Algorithm (the evolution loop in neuro_engine.py)
    .h     = C header file: the same weights as a C array, for the ESP32
    OOS    = out-of-sample: data the GA did not train on
"""
import argparse
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from fitness import KRAKEN_MAKER_FEE, KRAKEN_TAKER_FEE, STOPLOSS, backtest, score
from market_data import REPO_ROOT, STRATEGY_DIR, load_coins, split_dates, synthetic_coins
from daily_series import daily_table
from features import FEATURE_NAMES
from features_slow import SLOW_FEATURE_NAMES
from neuro_engine import GAConfig, Net, evolve, export_c_header, save_weights, vote
from report import full_report, summary_row

TOPOLOGY = [len(FEATURE_NAMES), 6, 3]   # 9-6-3, same as the ESP32 NeuroEvo library



def evolve_champion(net, train, validate, fee, stoploss, cooldown_hours, piece_days=90,
                    combine="spread", pop=60, generations=80, seed=42, log=None) -> dict:
    """Evolve on TRAIN; keep the generation champion that scores best on VALIDATE.
    Also used by walk_forward.py, which calls it once per period and seed.
    Returns {"g": genome, "val": validation score, "train": train score, "gen", "seconds"}."""
    def fitness_on(period):
        return lambda g: score([backtest(net.act(g, c.X), c.o, c.h, c.l, c.c, fee, stoploss,
                                         c.hours, cooldown_hours)
                                for c in period], piece_days, combine)

    train_fit, val_fit = fitness_on(train), fitness_on(validate)
    best = {"g": None, "val": -np.inf, "gen": -1}

    def check_validation(gen, champion):
        v = val_fit(champion)
        if v > best["val"]:
            best.update(g=champion.copy(), val=v, gen=gen)

    t0 = time.time()
    evolve(net, train_fit, GAConfig(pop_size=pop, generations=generations, seed=seed),
           on_generation=check_validation, log=log)
    best.update(train=train_fit(best["g"]), seconds=time.time() - t0)
    return best


def save_daily(folder, candidates, coins, splits, fee, stoploss, cooldown_hours, label):
    """One compressed table: the daily return and alpha of every candidate, on the whole
    history, marked with the split each day belongs to. "candidates" = {name: act function}."""
    parts = []
    for name, act in candidates.items():
        t = daily_table(act, coins, fee, stoploss, cooldown_hours).reset_index()
        t.insert(1, "candidate", name)
        parts.append(t)
    table = pd.concat(parts, ignore_index=True)
    table["split"] = "train"
    for split in ("validate", "test"):
        table.loc[table["date"] >= splits[split][0].floor("D"), "split"] = split
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{datetime.now():%Y%m%d-%H%M%S}-{label}-fee{fee * 1000:g}permille.csv.gz"
    table.to_csv(path, index=False, float_format="%.6g")
    return path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("data", nargs="*", help="folder(s) of *-1h.feather files, or single files")
    ap.add_argument("--synthetic", action="store_true")
    ap.add_argument("--generations", type=int, default=80)
    ap.add_argument("--seed", type=int, default=42, help="first random seed")
    ap.add_argument("--seeds", type=int, default=1, help="how many evolutions (seed, seed+1, ...)")
    ap.add_argument("--fee", type=float, default=KRAKEN_TAKER_FEE)
    ap.add_argument("--piece-days", type=int, default=90,
                    help="score every coin on pieces of this many days (0 = whole period)")
    ap.add_argument("--combine", choices=["spread", "worst"], default="spread",
                    help="how pieces become one score (see fitness.score)")
    ap.add_argument("--pop", type=int, default=60, help="population size")
    ap.add_argument("--inputs", choices=["fast", "slow"], default="fast",
                    help="fast = features.py (hours), slow = features_slow.py (days to months)")
    ap.add_argument("--candle-hours", type=int, default=1,
                    help="merge 1h candles into longer ones: 4 = 4h, 24 = daily. The inputs "
                         "count in candles, so 4h candles also make every input 4x slower")
    ap.add_argument("--stoploss", type=float, default=STOPLOSS, help="0 = off")
    ap.add_argument("--cooldown-hours", type=float, default=0.0,
                    help="no new buy for this long after a stoploss exit")
    ap.add_argument("--end", help="YYYY-MM-DD: evolve as if the data stopped there, so later "
                    "days stay unseen (needed by champion_gate.py)")
    ap.add_argument("--daily", default=str(REPO_ROOT / "results" / "daily"),
                    help='folder for every candidate\'s daily results ("" = do not save)')
    # Not the strategy folder by default: the paper bots load their weights from there, so a
    # trial run would change what they trade at their next restart.
    ap.add_argument("--out", help="default: user_data/candidate.json "
                    "(candidate_synthetic.json with --synthetic)")
    args = ap.parse_args()
    if not args.data and not args.synthetic:
        ap.error("give a data folder / files, or --synthetic")
    if args.out is None:
        name = "candidate_synthetic.json" if args.synthetic else "candidate.json"
        args.out = str(REPO_ROOT / "user_data" / name)
    elif args.synthetic and Path(args.out).resolve().is_relative_to(STRATEGY_DIR.resolve()):
        ap.error("--synthetic evolves on random data: its weights can't go where the bots read theirs")

    coins = synthetic_coins() if args.synthetic else load_coins(args.data, args.candle_hours, args.inputs)
    if args.end:
        end = pd.Timestamp(args.end, tz="UTC")
        coins = [c.window(c.date.iloc[0], end) for c in coins]
    data_end = max(c.date.iloc[-1] for c in coins) + pd.Timedelta(hours=args.candle_hours)
    splits = split_dates(coins)
    print(f"{len(coins)} coins: {', '.join(c.name for c in coins)}")
    for name, (a, b) in splits.items():
        print(f"  {name:9s} {a:%Y-%m-%d %H:%M} -> {b:%Y-%m-%d %H:%M} UTC"
              f"   (Freqtrade --timerange {a:%Y%m%d}-{b:%Y%m%d})")
    train = [c.window(*splits["train"]) for c in coins]
    validate = [c.window(*splits["validate"]) for c in coins]

    net = Net(TOPOLOGY)
    print(f"genome size: {net.genome_size} floats, fee {args.fee:.2%}/side, stoploss "
          f"{args.stoploss:.0%}, cooldown {args.cooldown_hours:g} h, score '{args.combine}'")

    def evolve_one(seed):
        best = evolve_champion(net, train, validate, args.fee, args.stoploss, args.cooldown_hours,
                               args.piece_days, args.combine, args.pop, args.generations, seed,
                               log=None if args.seeds > 1 else print)
        print(f"seed {seed}: evolved in {best['seconds']:.0f} s; picked generation {best['gen']} "
              f"(train score {best['train']:+.3f}, validation score {best['val']:+.3f})")
        return best

    runs = [evolve_one(args.seed + k) for k in range(args.seeds)]
    champions = [r["g"] for r in runs]
    if len(runs) > 1:
        act = lambda X: vote(net, champions, X)            # noqa: E731  (short and local)
        # One line per seed: if these disagree a lot, the GA found luck, not a rule.
        print("\n## Each seed alone (mean alpha/yr over 9 coins; net basket vs buy & hold basket)\n")
        print("| Seed | Validate alpha | Test alpha | Test basket | Test B&H |\n|---|---|---|---|---|")
        for k, g in enumerate(champions):
            one = lambda X, g=g: net.act(g, X)              # noqa: E731
            _, _, va, _ = summary_row(one, coins, *splits["validate"], args.fee, args.stoploss,
                                      args.cooldown_hours)
            tr, bh, ta, _ = summary_row(one, coins, *splits["test"], args.fee, args.stoploss,
                                        args.cooldown_hours)
            print(f"| {args.seed + k} | {va:+.2f} | {ta:+.2f} | {tr:+.1%} | {bh:+.1%} |")
        print(f"\n## Vote of all {len(champions)} champions")
    else:
        act = lambda X: net.act(champions[0], X)           # noqa: E731

    for fee in (args.fee, KRAKEN_MAKER_FEE) if args.fee != KRAKEN_MAKER_FEE else (args.fee,):
        print(f"\n## Results at {fee:.2%} fee\n")
        print(full_report(act, coins, fee, args.stoploss, args.cooldown_hours))

    best = max(runs, key=lambda r: r["val"])
    # The strategy checks this list, so slow-input weights can't be traded by mistake with
    # the fast inputs.
    meta = {"features": SLOW_FEATURE_NAMES if args.inputs == "slow" else FEATURE_NAMES, "fee": args.fee, "stoploss": args.stoploss,
            "cooldown_hours": args.cooldown_hours, "candle_hours": args.candle_hours,
            "coins": [c.name for c in coins], "picked_generation": best["gen"],
            "validation_score": best["val"], "data_end": f"{data_end:%Y-%m-%dT%H:%M}"}
    if len(runs) > 1:
        # "genome" stays a single net (the best on validation) so older readers still work;
        # report.py and a voting strategy use all of them.
        meta["vote_genomes"] = [g.tolist() for g in champions]
    save_weights(args.out, net, best["g"], meta)
    export_c_header(args.out.replace(".json", ".h"), net, best["g"])
    print(f"\nsaved {args.out} and {args.out.replace('.json', '.h')}")

    if args.daily and not args.synthetic:
        candidates = {f"seed{args.seed + k}": (lambda X, g=g: net.act(g, X))
                      for k, g in enumerate(champions)}
        if len(champions) > 1:
            candidates["vote"] = act
        # Charged at the fee the bots would really pay, whatever fee was used to evolve.
        daily_fee = KRAKEN_MAKER_FEE if args.inputs == "slow" else KRAKEN_TAKER_FEE
        path = save_daily(Path(args.daily), candidates, coins, splits, daily_fee, args.stoploss,
                          args.cooldown_hours, f"{args.inputs}-end{data_end:%Y%m%d}")
        print(f"saved daily results of {len(candidates)} candidates to {path}")


if __name__ == "__main__":
    main()
