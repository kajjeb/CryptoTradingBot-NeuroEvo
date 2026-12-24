"""
champion_gate.py - Should newly evolved weights replace the ones the bots trade now?

Both sets are tested on the SAME days, and only on days NEITHER saw while being evolved
(after both were frozen). The new set replaces the old one only if it clearly wins there.

The monthly routine:
    1. Evolve the candidate on data that stops at least 30 days ago (for a run on 2027-01-07,
       stop at 2026-12-07):
           python neuroevo/evolve.py user_data/data/binance --inputs slow --candle-hours 24 \\
               --cooldown-hours 24 --fee 0 --seeds 15 --end 2026-12-07 \\
               --out user_data/candidate_slow.json
    2. Compare it on the days after that date (use up-to-date data):
           python neuroevo/champion_gate.py user_data/data/binance \\
               --candidate user_data/candidate_slow.json --champion-frozen 2026-12-07
Each comparison is written to doc/holdout-looks.md, because every look at held-out days
makes them a little less "unseen".

Abbreviations used below:
    champion   = the weights the paper bots trade now
    candidate  = newly evolved weights that would replace them
    frozen     = the last date whose prices could have influenced a set of weights
    bootstrap  = re-drawing the daily differences many times, in blocks of neighbouring days,
                 to see how often the candidate would still come out ahead
    alpha      = timing skill, see daily_series.py
"""
import argparse
import sys
from datetime import date

import numpy as np
import pandas as pd

from daily_series import daily_table, load_model
from fitness import KRAKEN_MAKER_FEE
from market_data import REPO_ROOT, STRATEGY_DIR, load_coins

LOG = REPO_ROOT / "doc" / "holdout-looks.md"


def block_bootstrap(diff: np.ndarray, block: int = 10, draws: int = 10000, seed: int = 0) -> float:
    """Share of re-drawn histories in which the average daily difference is above zero.
    Blocks keep neighbouring days together, since a trade lasts several days."""
    rng = np.random.default_rng(seed)
    n = len(diff)
    starts = rng.integers(0, n, (draws, -(-n // block)))
    index = ((starts[:, :, None] + np.arange(block)) % n).reshape(draws, -1)[:, :n]
    return float((diff[index].mean(axis=1) > 1e-12).mean())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("data", nargs="+", help="folder(s) of *-1h.feather files, up to date")
    ap.add_argument("--champion", default=str(STRATEGY_DIR / "trader_weights_slow.json"))
    ap.add_argument("--candidate", required=True)
    ap.add_argument("--champion-frozen", help="YYYY-MM-DD, for weights saved without a data_end")
    ap.add_argument("--min-days", type=int, default=30)
    ap.add_argument("--share", type=float, default=0.8, help="bootstrap share needed to swap")
    ap.add_argument("--fee", type=float, default=KRAKEN_MAKER_FEE)
    args = ap.parse_args()

    old, new = load_model(args.champion), load_model(args.candidate)
    frozen_old = args.champion_frozen or old["data_end"]
    if not frozen_old:
        sys.exit("the champion file has no data_end: give --champion-frozen YYYY-MM-DD")
    if not new["data_end"]:
        sys.exit("the candidate file has no data_end: evolve it with the current evolve.py")
    if (old["inputs"], old["hours"]) != (new["inputs"], new["hours"]):
        sys.exit("champion and candidate use different inputs or candle lengths")
    since = max(pd.Timestamp(frozen_old, tz="UTC"), pd.Timestamp(new["data_end"], tz="UTC"))

    coins = load_coins(args.data, old["hours"], old["inputs"])
    coins = [c.window(since, c.date.iloc[-1] + pd.Timedelta(days=1)) for c in coins]
    a, b = (daily_table(m["act"], coins, args.fee, m["stoploss"], m["cooldown"]) for m in (old, new))
    if len(a) < args.min_days:
        sys.exit(f"only {len(a)} unseen days since {since:%Y-%m-%d}, need {args.min_days}: "
                 "keep the champion, or evolve the candidate with an earlier --end")

    share = block_bootstrap((b["alpha"] - a["alpha"]).to_numpy())
    ret_old, ret_new = (float(np.prod(1 + t["ret"]) - 1) for t in (a, b))
    swap = share >= args.share and ret_new > ret_old
    verdict = "SWAP to the candidate" if swap else "KEEP the champion"

    looks = LOG.read_text().count("\n| 2") if LOG.exists() else 0
    if not LOG.exists():
        LOG.write_text("# Looks at held-out days (written by neuroevo/champion_gate.py)\n\n"
                       "| Run on | Days judged | Champion | Candidate | Champion return | "
                       "Candidate return | Bootstrap share | Verdict |\n|---|---|---|---|---|---|---|---|\n")
    with LOG.open("a") as f:
        f.write(f"| {date.today()} | {a.index[0]:%Y-%m-%d} to {a.index[-1]:%Y-%m-%d} ({len(a)}) | "
                f"{old['sha']} | {new['sha']} | {ret_old:+.2%} | {ret_new:+.2%} | {share:.0%} | "
                f"{verdict} |\n")

    print(f"{len(a)} unseen days, {a.index[0]:%Y-%m-%d} to {a.index[-1]:%Y-%m-%d}, "
          f"{len(coins)} coins, {args.fee:.2%} fee")
    print(f"  champion  return {ret_old:+.2%}, alpha {a['alpha'].sum():+.4f}")
    print(f"  candidate return {ret_new:+.2%}, alpha {b['alpha'].sum():+.4f}")
    print(f"  candidate ahead in {share:.0%} of bootstrap draws (need {args.share:.0%})")
    print(f"{verdict}   (earlier looks logged: {looks}; written to {LOG.relative_to(REPO_ROOT)})")


if __name__ == "__main__":
    main()
