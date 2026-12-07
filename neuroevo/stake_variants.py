"""
stake_variants.py - Same walk-forward nets, different ways of deciding HOW MUCH to stake.

Reads the genomes walk_forward.py saved with --cache (no new evolution, so the nets and their
signals are exactly the round 1 ones) and compares, per coin, on every 4-month test piece:

    vote       all-or-nothing: the whole coin stake (1/9 of the account) when the vote is in
    fraction   each of the 15 nets trades its own 1/15 of the coin stake on its own signals,
               so the stake grows with the number of nets that are in (research idea A1)
    voltarget  the vote, but each trade's stake = min(1, target / coin's 30-day volatility at
               entry) x the coin stake; target = median 30-day volatility of all coins over the
               data known before the piece (research idea 17)
    volexit    the vote, but forced to cash while the coin's 30-day volatility is above the
               80th percentile of its own past 365 days (research idea A2; 80 fixed in advance)
    minhold    voltarget, plus: after a buy stay in at least 7 days, after a SELL stay out at
               least 7 days; the 8% stoploss still fires (research idea 32; 7 fixed in advance)

Every variant is one more configuration tried: see doc/trial-log.md.

Usage (from the repository root, ~1 minute with the cache):
    python neuroevo/walk_forward.py user_data/data/binance --seeds 15 --seed 100 --cache wf.json
    python neuroevo/stake_variants.py user_data/data/binance --cache wf.json

Abbreviations used below:
    vol30    = standard deviation of daily log returns over the last 30 days (how wild a coin is)
    stake    = share of the coin's money that is put into the coin during a trade
    exposure = average stake x time in the coin (0 = always cash, 1 = always fully in)
    B&H, Sharpe, capture, DSR: see walk_forward.py
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from fitness import KRAKEN_MAKER_FEE, STOPLOSS, backtest
from market_data import load_coins, read_candles   # also puts the strategy folder on the path
from features_slow import SLOW_FEATURE_NAMES  # noqa: E402
from neuro_engine import Net, vote
from walk_forward import STEP, basket_daily, deflated_sharpe, summarize

VARIANTS = ("vote", "fraction", "voltarget", "volexit", "minhold")
MIN_HOLD_DAYS = 7          # fixed before testing (research idea 32)


def daily_returns(st, stake=None):
    """Per-candle returns of one coin's account. stake[t] = share invested during candle t."""
    r = np.diff(np.concatenate(([1.0], st["equity"]))) / np.concatenate(([1.0], st["equity"][:-1]))
    return r if stake is None else r * stake


def trade_stake(st, w):
    """Stake fixed at each trade's entry: w at the entry candle, held until the exit."""
    held = st["held"]
    stake = np.zeros_like(held)
    cur = 1.0
    for t in range(len(held)):
        if held[t] and (t == 0 or not held[t - 1]):
            cur = w[t - 1] if t > 0 else w[0]       # decided at the entry candle's close
        stake[t] = cur if held[t] else (w[t] if t + 1 < len(held) and held[t + 1] else 1.0)
    return stake


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("data", nargs="+")
    ap.add_argument("--cache", required=True, help="genomes saved by walk_forward.py --cache")
    ap.add_argument("--fee", type=float, default=KRAKEN_MAKER_FEE)
    ap.add_argument("--stoploss", type=float, default=STOPLOSS)
    ap.add_argument("--cooldown-hours", type=float, default=24)
    ap.add_argument("--trials", type=int, default=45, help="trials so far, see doc/trial-log.md")
    args = ap.parse_args()
    paths = []
    for p in map(Path, args.data):
        paths += sorted(p.glob("*-1h.feather")) if p.is_dir() else [p]
    coins = load_coins([str(p) for p in paths], 24, "slow")
    net = Net([len(SLOW_FEATURE_NAMES), 6, 3])
    cache = json.loads(Path(args.cache).read_text())
    fee, sl, cd = args.fee, args.stoploss, args.cooldown_hours

    # 30-day volatility of every coin, from the full daily history (only past days are used)
    vol = {}
    for p, c in zip(paths, coins):
        lc = np.log(read_candles(p, 24).set_index("date")["close"])
        vol[c.name] = lc.diff().rolling(30).std()
    all_vol = pd.concat(vol.values(), axis=1)

    daily = {k: [] for k in VARIANTS + ("B&H",)}
    caps = {k: [] for k in VARIANTS}
    expo = {k: [] for k in VARIANTS}
    trips = {k: 0 for k in VARIANTS}
    rows = []
    end = max(c.date.iloc[-1] for c in coins) + pd.Timedelta(days=1)
    for key in sorted(cache):
        a = pd.Timestamp(key, tz="UTC")
        b = min(a + STEP, end)
        champs = [np.array(g) for g in cache[key]]
        target = float(np.nanmedian(all_vol[all_vol.index < a].to_numpy()))
        test = [c.window(a, b) for c in coins]
        per = {k: [] for k in VARIANTS}
        for w in test:
            v = vol[w.name].reindex(w.date).to_numpy()
            base = backtest(vote(net, champs, w.X), w.o, w.h, w.l, w.c, fee, sl, w.hours, cd)
            per["vote"].append((daily_returns(base), base["held"]))
            singles = [backtest(net.act(g, w.X), w.o, w.h, w.l, w.c, fee, sl, w.hours, cd)
                       for g in champs]
            per["fraction"].append((np.mean([daily_returns(s) for s in singles], axis=0),
                                    np.mean([s["held"] for s in singles], axis=0)))
            stake = trade_stake(base, np.minimum(1.0, target / v))
            per["voltarget"].append((daily_returns(base, stake), base["held"] * stake))
            hist = vol[w.name]
            spike = (hist > hist.rolling(365, min_periods=180).quantile(0.8)).reindex(w.date).to_numpy()
            acts = vote(net, champs, w.X)
            acts[spike] = 2                                     # SELL: stay in cash
            ex = backtest(acts, w.o, w.h, w.l, w.c, fee, sl, w.hours, cd)
            per["volexit"].append((daily_returns(ex), ex["held"]))
            mh = backtest(vote(net, champs, w.X), w.o, w.h, w.l, w.c, fee, sl, w.hours, cd,
                          MIN_HOLD_DAYS * 24)
            stake = trade_stake(mh, np.minimum(1.0, target / v))
            per["minhold"].append((daily_returns(mh, stake), mh["held"] * stake))
            for k, st in (("vote", base), ("voltarget", base), ("volexit", ex), ("minhold", mh)):
                trips[k] += st["round_trips"]
            trips["fraction"] += sum(x["round_trips"] for x in singles) / len(singles)
        bh = [w.c[-1] / w.c[0] - 1 for w in test]
        bh_daily = basket_daily([{"equity": w.c / w.c[0]} for w in test])
        daily["B&H"].append(bh_daily)
        row = [f"{a:%Y-%m-%d} → {b:%Y-%m-%d}", f"{np.prod(1 + bh_daily) - 1:+.1%}"]
        for k in VARIANTS:
            eqs = [{"equity": np.cumprod(1 + r)} for r, _ in per[k]]
            r = basket_daily(eqs)
            daily[k].append(r)
            row.append(f"{np.prod(1 + r) - 1:+.1%}")
            caps[k] += [(e["equity"][-1] - 1, x) for e, x in zip(eqs, bh)]
            expo[k] += [float(np.mean(h)) for _, h in per[k]]
        rows.append(row)

    print("## Each test piece (9-coin basket, after fees)\n")
    print("| Test piece | B&H | " + " | ".join(VARIANTS) + " |")
    print("|---|---|" + "---|" * len(VARIANTS))
    for row in rows:
        print("| " + " | ".join(row) + " |")
    print("\n## Glued out-of-sample record\n")
    print("| Variant | Return | Sharpe/yr | Max drawdown | Up-capture | Down-capture | Exposure | "
          "Round trips | DSR |")
    print("|---|---|---|---|---|---|---|---|---|")
    for k in VARIANTS + ("B&H",):
        r = np.concatenate(daily[k])
        _, ret, sh, dd = summarize(k, r)
        if k in caps:
            up = [(s, x) for s, x in caps[k] if x > 0]
            dn = [(s, x) for s, x in caps[k] if x <= 0]
            cap = (f"{sum(s for s, _ in up) / sum(x for _, x in up):.0%} | "
                   f"{sum(s for s, _ in dn) / sum(x for _, x in dn):.0%} | {np.mean(expo[k]):.0%} | "
                   f"{trips[k]:.0f}")
            dsr = f"{deflated_sharpe(r, args.trials):.0%}"
        else:
            cap, dsr = "100% | 100% | 100% | 0", "-"
        print(f"| {k} | {ret:+.1%} | {sh:.2f} | {dd:.1%} | {cap} | {dsr} |")


if __name__ == "__main__":
    main()
