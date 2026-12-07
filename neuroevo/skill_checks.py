"""
skill_checks.py - Two report-only checks of the frozen strategy (vol-targeted vote with the
7-day minimum hold, `minhold` in stake_variants.py) on the walk-forward nets. Nothing is
changed or chosen here, so these add no trials to doc/trial-log.md.

1. Random timing (research idea 33). Is the profit timing skill, or just "being in cash a lot
   in a falling market"? For every coin and test piece we keep the strategy's own trades
   (their lengths and stakes) but put them on random dates, 1,000 times. Same coins, same
   number of trades, same days in the market, same stakes, same fees: only the timing
   differs. If the real strategy beats ~95% of the random ones, the timing matters.
2. Results by market regime (research idea 34). Each day is labelled by Bitcoin's return over
   the previous 90 days: bull (> +20%), bear (< -20%), sideways (in between); thresholds
   fixed before looking. Does the edge only come from dodging bear markets?

Both checks price a trade the simple way: bought at a day's close, sold at a later day's
close, 0.40% fee each way, times the stake. The real backtest sells a stopped trade at the
stop price instead, so the numbers differ a little from stake_variants.py; the comparison
real vs random uses the same simple pricing for both.

Usage (from the repository root, ~1 minute):
    python neuroevo/skill_checks.py user_data/data/binance --cache wf.json

Abbreviations used below:
    sims       = simulations (random versions of the strategy)
    percentile = share of the random versions that the real strategy beats
    alpha      = strategy return minus (share of days in the coin x buy & hold return)
    B&H        = buy & hold
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from fitness import KRAKEN_MAKER_FEE, STOPLOSS, backtest
from market_data import load_coins, read_candles
from features_slow import SLOW_FEATURE_NAMES  # noqa: E402  (path set by market_data)
from neuro_engine import Net, vote
from stake_variants import MIN_HOLD_DAYS, trade_stake
from walk_forward import STEP

SIMS = 1000
REGIMES = ("bull", "sideways", "bear")


def trades(held, stake):
    """[(entry index, exit index, stake)]: bought at the close of `entry`, sold at the close of
    `exit` (the last day in the coin)."""
    out, t, n = [], 0, len(held)
    while t < n:
        if held[t]:
            j = t
            while j < n and held[j]:
                j += 1
            out.append((t - 1, j - 1, stake[t]))
            t = j
        else:
            t += 1
    return out


def trade_value(c, tr, fee):
    """Money multiple of one coin's account after these trades (1.0 = unchanged)."""
    v = 1.0
    for a, b, s in tr:
        v *= 1 + s * (c[b] / c[a] * (1 - fee) ** 2 - 1)
    return v


def random_trades(n, tr, rng):
    """The same trade lengths and stakes in random order on random, non-overlapping dates."""
    if not tr:
        return tr
    lens = np.array([b - a for a, b, _ in tr], dtype=int)
    stakes = np.array([s for _, _, s in tr])
    order = rng.permutation(len(tr))
    free = int(n - 1 - lens.sum() - len(tr))          # spare days once every trade has a 1-day gap
    if free < 0:
        return tr
    # "stars and bars": spread the spare days over the gaps before each trade, at random
    q = np.sort(rng.choice(free + len(tr), len(tr), replace=False)) - np.arange(len(tr))
    gaps = np.diff(np.concatenate(([0], q)))
    out, t = [], 0
    for k, g in zip(order, gaps):
        a = t + g
        out.append((a, a + lens[k], stakes[k]))
        t = a + lens[k] + 1
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("data", nargs="+")
    ap.add_argument("--cache", required=True)
    ap.add_argument("--fee", type=float, default=KRAKEN_MAKER_FEE)
    ap.add_argument("--variant", choices=["minhold", "vote", "reentry20"], default="minhold",
                    help="which strategy to check: minhold (round 4), the plain vote, or the "
                         "vote with re-entry only on a new 20-day high (trial 50); the last two "
                         "use the full stake")
    args = ap.parse_args()
    paths = []
    for p in map(Path, args.data):
        paths += sorted(p.glob("*-1h.feather")) if p.is_dir() else [p]
    coins = load_coins([str(p) for p in paths], 24, "slow")
    net = Net([len(SLOW_FEATURE_NAMES), 6, 3])
    cache = json.loads(Path(args.cache).read_text())
    vol, closes = {}, {}
    for p, c in zip(paths, coins):
        closes[c.name] = read_candles(p, 24).set_index("date")["close"]
        vol[c.name] = np.log(closes[c.name]).diff().rolling(30).std()
    all_vol = pd.concat(vol.values(), axis=1)
    btc = closes[next(k for k in closes if k.startswith("BTC/"))]
    btc90 = btc / btc.shift(90) - 1
    regime = pd.Series(np.where(btc90 > 0.2, "bull", np.where(btc90 < -0.2, "bear", "sideways")),
                       index=btc.index)
    rng = np.random.default_rng(0)
    end = max(c.date.iloc[-1] for c in coins) + pd.Timedelta(days=1)

    rows, real_glued, sims_glued = [], 1.0, np.ones(SIMS)
    reg = {r: {"strat": [], "bh": [], "held": [], "entries": 0} for r in REGIMES}
    for key in sorted(cache):
        a = pd.Timestamp(key, tz="UTC")
        b = min(a + STEP, end)
        champs = [np.array(g) for g in cache[key]]
        target = float(np.nanmedian(all_vol[all_vol.index < a].to_numpy()))
        real, sims = [], np.zeros((SIMS, len(coins)))
        for k, c in enumerate(coins):
            w = c.window(a, b)
            v = vol[c.name].reindex(w.date).to_numpy()
            acts = vote(net, champs, w.X)
            if args.variant == "minhold":
                st = backtest(acts, w.o, w.h, w.l, w.c, args.fee, STOPLOSS, w.hours, 24,
                              MIN_HOLD_DAYS * 24)
                stake = trade_stake(st, np.minimum(1.0, target / v))
            else:
                cl = closes[c.name]
                ok = None
                if args.variant == "reentry20":
                    ok = (cl > cl.shift(1).rolling(20).max()).reindex(w.date).fillna(False).to_numpy(bool)
                st = backtest(acts, w.o, w.h, w.l, w.c, args.fee, STOPLOSS, w.hours, 24, reentry_ok=ok)
                stake = np.ones(len(w.c))
            tr = [t for t in trades(st["held"], stake) if t[0] >= 0]
            real.append(trade_value(w.c, tr, args.fee))
            sims[:, k] = [trade_value(w.c, random_trades(len(w.c), tr, rng), args.fee)
                          for _ in range(SIMS)]
            # daily numbers for the regime table (simple pricing, stake-weighted)
            lab = regime.reindex(w.date).to_numpy()
            mkt = np.concatenate(([0.0], w.c[1:] / w.c[:-1] - 1))
            inpos, fees = np.zeros(len(w.c)), np.zeros(len(w.c))
            for e, x, s in tr:
                inpos[e + 1:x + 1] = s
                fees[e] += s * args.fee
                fees[x] += s * args.fee
            for r in REGIMES:
                m = lab == r
                reg[r]["strat"] += list(inpos[m] * mkt[m] - fees[m])
                reg[r]["bh"] += list(mkt[m])
                reg[r]["held"] += list(inpos[m])
                reg[r]["entries"] += sum(1 for e, _, _ in tr if lab[e] == r)
        real_b, sims_b = np.mean(real), sims.mean(axis=1)
        real_glued *= real_b
        sims_glued *= sims_b
        rows.append(f"| {a:%Y-%m-%d} → {b:%Y-%m-%d} | {real_b - 1:+.1%} | "
                    f"{np.median(sims_b) - 1:+.1%} | {np.mean(sims_b < real_b):.0%} |")
        print("done", key, flush=True)

    print("\n## 1. Real timing vs the same trades on random dates (1,000 per piece)\n")
    print("| Test piece | Real basket | Median random basket | Real beats |\n|---|---|---|---|")
    print("\n".join(rows))
    print(f"| **All 8 pieces glued** | **{real_glued - 1:+.1%}** | "
          f"**{np.median(sims_glued) - 1:+.1%}** | **{np.mean(sims_glued < real_glued):.0%}** |")

    print("\n## 2. By market regime (Bitcoin's return over the previous 90 days)\n")
    print("| Regime | Days (coin-days) | Strategy, per year | Buy & hold, per year | "
          "In market | Alpha per year | Entries |\n|---|---|---|---|---|---|---|")
    for r in REGIMES:
        s, bh, h = (np.array(reg[r][k]) for k in ("strat", "bh", "held"))
        if not len(s):
            continue
        sy, by = s.mean() * 365, bh.mean() * 365
        print(f"| {r} | {len(s)} | {sy:+.0%} | {by:+.0%} | {h.mean():.0%} | "
              f"{sy - h.mean() * by:+.0%} | {reg[r]['entries']} |")
    print("\nPer-year figures are the average daily return x 365 (not compounded). Fees are "
          "charged on the day of each entry and exit.")


if __name__ == "__main__":
    main()
