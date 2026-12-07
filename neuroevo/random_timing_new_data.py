"""
random_timing_new_data.py - the random-timing check of skill_checks.py, run on the new data
(round 10, report-only: no choice is made from it, so it is not a trial).

skill_checks.py asks: would the same trades (same number, same lengths) placed on random dates
have done as well? It ran only on our 9 coins in 2024-26, the data every choice was made on.
This runs the same check, for the plain vote and for the vote with re-entry only on a new
20-day high (trial 50), on data no choice was made on:
    A2  8 coins it never trained on, 2019-04 → 2022-12 (nets re-evolved on the 6 old coins)
    B   the same 8 coins + FTT, 2024-04 → 2026-10 (the round 1 walk-forward nets)

"Real beats" = share of the 1,000 random copies whose basket made less than the real one.
Around 50% = no timing; 95% or more = timing very unlikely to be luck on this data alone.

Run:
    python neuroevo/random_timing_new_data.py --archive <binance-archive> --current <binance> \
        --cache-a wf_old.json --cache-b wf.json
"""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from fitness import KRAKEN_MAKER_FEE, STOPLOSS, backtest
from market_data import make_coin
from features_slow import SLOW_FEATURE_NAMES  # noqa: E402  (path set by market_data)
from neuro_engine import Net, vote
from new_data_test import MIN_DAYS, UNSEEN, load_daily
from skill_checks import SIMS, random_trades, trade_value, trades
from walk_forward import STEP


def check(pieces, coins, closes, net, fee, variant, rng):
    """Rows for one data set: per piece real basket, median random basket, share beaten."""
    rows, real_glued, sims_glued = [], 1.0, np.ones(SIMS)
    for a, b, champs, names in pieces:
        real, sims = [], []
        for n in names:
            w = coins[n].window(a, b)
            if len(w.c) < MIN_DAYS:
                continue
            ok = None
            if variant == "reentry20":
                cl = closes[n]
                ok = (cl > cl.shift(1).rolling(20).max()).reindex(w.date).fillna(False).to_numpy(bool)
            st = backtest(vote(net, champs, w.X), w.o, w.h, w.l, w.c, fee, STOPLOSS, w.hours, 24,
                          reentry_ok=ok)
            tr = [t for t in trades(st["held"], np.ones(len(w.c))) if t[0] >= 0]
            real.append(trade_value(w.c, tr, fee))
            sims.append([trade_value(w.c, random_trades(len(w.c), tr, rng), fee) for _ in range(SIMS)])
        if not real:
            continue
        real_b, sims_b = np.mean(real), np.mean(sims, axis=0)
        real_glued *= real_b
        sims_glued *= sims_b
        rows.append((f"{a:%Y-%m-%d} → {b:%Y-%m-%d}", real_b - 1, np.median(sims_b) - 1,
                     np.mean(sims_b < real_b)))
    rows.append(("**All pieces glued**", real_glued - 1, np.median(sims_glued) - 1,
                 np.mean(sims_glued < real_glued)))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--archive", required=True)
    ap.add_argument("--current", required=True)
    ap.add_argument("--cache-a", required=True, help="Part A genomes from new_data_test.py")
    ap.add_argument("--cache-b", required=True, help="walk_forward.py --cache file")
    ap.add_argument("--fee", type=float, default=KRAKEN_MAKER_FEE)
    args = ap.parse_args()

    daily = load_daily(Path(args.archive), Path(args.current))
    btc = daily["BTC"]
    coins = {k: make_coin(f"{k}/USDT", df, 24, "slow", btc) for k, df in daily.items()}
    closes = {k: df.set_index("date")["close"] for k, df in daily.items()}
    net = Net([len(SLOW_FEATURE_NAMES), 6, 3])

    cache_a = json.loads(Path(args.cache_a).read_text())
    a2 = [(pd.Timestamp(k, tz="UTC"), min(pd.Timestamp(k, tz="UTC") + STEP,
                                          pd.Timestamp("2022-12-01", tz="UTC")),
           [np.array(g) for g in v], UNSEEN) for k, v in sorted(cache_a.items())]
    cache_b = json.loads(Path(args.cache_b).read_text())
    end_b = min(coins[n].date.iloc[-1] for n in UNSEEN) + pd.Timedelta(days=1)
    bset = []
    for k, v in sorted(cache_b.items()):
        a = pd.Timestamp(k, tz="UTC")
        b = min(a + STEP, end_b)
        if b - a >= pd.Timedelta(days=MIN_DAYS):
            bset.append((a, b, [np.array(g) for g in v], UNSEEN + ["FTT"]))

    for title, pieces in (("A2. 8 unseen coins, 2019-04 → 2022-12", a2),
                          ("B. 8 unseen coins + FTT, 2024-04 → 2026-10", bset)):
        res = {v: check(pieces, coins, closes, net, args.fee, v, np.random.default_rng(0))
               for v in ("vote", "reentry20")}
        print(f"\n### {title}\n")
        print("| Test piece | vote real | vote random median | vote beats | "
              "reentry20 real | reentry20 random median | reentry20 beats |")
        print("|---|---|---|---|---|---|---|")
        for (p, r1, m1, s1), (_, r2, m2, s2) in zip(res["vote"], res["reentry20"]):
            print(f"| {p} | {r1:+.1%} | {m1:+.1%} | {s1:.0%} | {r2:+.1%} | {m2:+.1%} | {s2:.0%} |")


if __name__ == "__main__":
    main()
