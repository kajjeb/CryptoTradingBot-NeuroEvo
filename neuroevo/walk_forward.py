"""
walk_forward.py - Re-evolve the slow daily vote period after period, and test each one on
the months that follow, next to simple trend rules.

Why: the step 2 round 3 result (+12% while the market fell 37%) rests on ONE test period,
a falling market, looked at many times. Walk-forward asks the honest question again and
again: "with only the data known at that date, what would we have evolved, and how did it
do over the next months?" The test periods cover rallies, falls and sideways stretches.

    period k:  [ train: everything before ][ validate: 4 months ][ test: next 4 months ]
    period k+1 starts 4 months later; train grows ("expanding window").

The 4-month test pieces are glued together into one out-of-sample record, 2024-04 to now.

Simple rules tested on exactly the same days, fee, stoploss and cooldown (if one of them
does as well as the vote, prefer it: fewer knobs, less to overfit):
    sma200  hold each coin while its daily close is above its 200-day average
    sma50   the same with the 50-day average
    btc200  hold every coin while BITCOIN's close is above Bitcoin's 200-day average

Usage (from the repository root, about 10 minutes for 8 periods x 15 seeds):
    python neuroevo/walk_forward.py user_data/data/binance --seeds 15 --seed 100

Abbreviations used below:
    B&H      = buy & hold: buy at the start of the test piece, never sell
    SMA      = Simple Moving Average (plain average of the last N daily closes)
    capture  = up-capture: what share of the market's gain the strategy kept when the market
               rose; down-capture: what share of the market's loss it took when it fell.
               Wanted: high up-capture, low down-capture.
    agree    = share of days on which the vote and a rule are both in the coin or both in cash
    Sharpe   = mean daily return / its standard deviation, x sqrt(365) for a yearly figure
    DSR      = Deflated Sharpe Ratio (Bailey & Lopez de Prado, 2014): the probability that the
               real Sharpe is above 0, after allowing for how many configurations we tried
               before this one (more tries = more chance one looks good by luck)
    OOS      = out-of-sample: data the GA did not train on
"""
import argparse
import json
import math
from pathlib import Path
from statistics import NormalDist

import numpy as np
import pandas as pd

from evolve import evolve_champion
from fitness import KRAKEN_MAKER_FEE, STOPLOSS, backtest
from features_slow import SLOW_FEATURE_NAMES
from market_data import load_coins, read_candles
from neuro_engine import Net, vote

FIRST_TEST = pd.Timestamp("2024-04-01", tz="UTC")
STEP = pd.DateOffset(months=4)                    # length of each validate and test piece
RULES = ("sma200", "sma50", "btc200")


def rule_actions(coins, paths):
    """{rule: [one action array per coin, aligned with coin.date]}. BUY while above, SELL below."""
    closes = {}
    for p in paths:      # full daily history, so the 200-day average is ready from day one
        df = read_candles(p, 24).set_index("date")["close"]
        closes[p.name.split("-")[0].replace("_", "/")] = df
    btc = closes[next(k for k in closes if k.startswith("BTC/"))]
    out = {r: [] for r in RULES}
    for c in coins:
        cl = closes[c.name]
        for rule, series, n in (("sma200", cl, 200), ("sma50", cl, 50), ("btc200", btc, 200)):
            above = (series > series.rolling(n).mean()).reindex(c.date).to_numpy()
            out[rule].append(np.where(above, 0, 2))           # 0 = BUY, 2 = SELL
    return out


def run_piece(actions, win, fee, stoploss, cooldown):
    return [backtest(a, w.o, w.h, w.l, w.c, fee, stoploss, w.hours, cooldown)
            for a, w in zip(actions, win)]


def basket_daily(stats):
    """Daily returns of the equal-weight basket (each coin 1/N at the start of the piece)."""
    n = min(len(s["equity"]) for s in stats)
    eq = np.mean([s["equity"][:n] for s in stats], axis=0)
    return np.diff(np.concatenate(([1.0], eq))) / np.concatenate(([1.0], eq[:-1]))


def deflated_sharpe(r, trials):
    """Probability that the true daily Sharpe > 0 given `trials` configurations were tried."""
    nd, T = NormalDist(), len(r)
    sr = r.mean() / r.std()
    skew = float(((r - r.mean()) ** 3).mean() / r.std() ** 3)
    kurt = float(((r - r.mean()) ** 4).mean() / r.std() ** 4)
    sd_sr = 1 / math.sqrt(T - 1)            # spread of a Sharpe estimate when the truth is 0
    g = 0.5772156649                        # Euler-Mascheroni constant (from the DSR formula)
    sr0 = 0.0 if trials <= 1 else sd_sr * ((1 - g) * nd.inv_cdf(1 - 1 / trials) + g * nd.inv_cdf(1 - 1 / (trials * math.e)))
    z = (sr - sr0) * math.sqrt(T - 1) / math.sqrt(1 - skew * sr + (kurt - 1) / 4 * sr ** 2)
    return nd.cdf(z)


def blend_monthly(r1, r2, dates):
    """Daily returns of 50% in strategy 1 + 50% in strategy 2, set back to 50/50 at the start of
    every month (research idea 39)."""
    a = b = 0.5
    out = np.zeros(len(r1))
    month = None
    for t, d in enumerate(dates):
        if d.month != month:                 # rebalance before the first day of a month
            a = b = (a + b) / 2
            month = d.month
        before = a + b
        a, b = a * (1 + r1[t]), b * (1 + r2[t])
        out[t] = (a + b) / before - 1
    return out


def blend_table(pieces, other="sma50"):
    """pieces: [(label, {"vote": r, other: r, "B&H": r}, dates)]. Prints the blend check."""
    rows = ["| Strategy | Return | Sharpe/yr | Max drawdown | Worst piece |", "|---|---|---|---|---|"]
    series = {"vote": [], other: [], "blend 50/50": [], "B&H": []}
    for _, rs, dates in pieces:
        for k in ("vote", other, "B&H"):
            series[k].append(rs[k])
        series["blend 50/50"].append(blend_monthly(rs["vote"], rs[other], dates))
    for k, parts in series.items():
        r = np.concatenate(parts)
        _, ret, sh, dd = summarize(k, r)
        worst = min(np.prod(1 + p) - 1 for p in parts)
        rows.append(f"| {k} | {ret:+.1%} | {sh:.2f} | {dd:.1%} | {worst:+.1%} |")
    return "\n".join(rows)


def summarize(name, r):
    eq = np.cumprod(1 + r)
    dd = float(np.max(1 - eq / np.maximum.accumulate(eq)))
    return name, eq[-1] - 1, r.mean() / r.std() * math.sqrt(365), dd


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("data", nargs="+", help="folder(s) of *-1h.feather files")
    ap.add_argument("--seeds", type=int, default=15)
    ap.add_argument("--seed", type=int, default=100)
    ap.add_argument("--evolve-fee", type=float, default=0.0, help="fee while evolving")
    ap.add_argument("--fee", type=float, default=KRAKEN_MAKER_FEE, help="fee charged in tests")
    ap.add_argument("--stoploss", type=float, default=STOPLOSS)
    ap.add_argument("--cooldown-hours", type=float, default=24)
    ap.add_argument("--generations", type=int, default=80)
    ap.add_argument("--cache", help="JSON file: save each period's genomes there, or reuse them "
                    "if it exists (skips the 12-minute evolution; vol_sizing.py reads it too)")
    ap.add_argument("--trials", type=int, default=40,
                    help="configurations tried in step 2 so far, for the deflated Sharpe")
    args = ap.parse_args()

    paths = []
    for p in map(Path, args.data):
        paths += sorted(p.glob("*-1h.feather")) if p.is_dir() else [p]
    coins = load_coins([str(p) for p in paths], 24, "slow")
    rules = rule_actions(coins, paths)
    net = Net([len(SLOW_FEATURE_NAMES), 6, 3])
    first, end = coins[0].date.iloc[0], max(c.date.iloc[-1] for c in coins) + pd.Timedelta(days=1)
    fee, sl, cd = args.fee, args.stoploss, args.cooldown_hours
    print(f"{len(coins)} coins, inputs usable from {first:%Y-%m-%d}; evolve at fee "
          f"{args.evolve_fee:.2%}, test at {fee:.2%}/side, stoploss {sl:.0%}, cooldown {cd:g} h, "
          f"{args.seeds} seeds per period\n")

    cache = json.loads(Path(args.cache).read_text()) if args.cache and Path(args.cache).exists() else {}
    names = ("vote",) + RULES
    daily = {k: [] for k in names + ("B&H",)}
    rows, caps, agree = [], {k: [] for k in names}, {r: [] for r in RULES}
    blend_pieces = []
    test_a = FIRST_TEST
    while test_a < end - pd.Timedelta(days=30):
        test_b, val_a = min(test_a + STEP, end), test_a - STEP
        train = [c.window(first, val_a) for c in coins]
        val = [c.window(val_a, test_a) for c in coins]
        test = [c.window(test_a, test_b) for c in coins]
        key = f"{test_a:%Y-%m-%d}"
        if key not in cache:
            cache[key] = [evolve_champion(net, train, val, args.evolve_fee, sl, cd, 90, "spread",
                                          60, args.generations, args.seed + k)["g"].tolist()
                          for k in range(args.seeds)]
        champs = [np.array(g) for g in cache[key]]
        acts = {"vote": [vote(net, champs, w.X) for w in test]}
        for r in RULES:
            acts[r] = [a[(c.date >= test_a) & (c.date < test_b)] for a, c in zip(rules[r], coins)]
        stats = {k: run_piece(acts[k], test, fee, sl, cd) for k in names}
        bh = [w.c[-1] / w.c[0] - 1 for w in test]
        bh_daily = basket_daily([{"equity": w.c / w.c[0]} for w in test])
        daily["B&H"].append(bh_daily)
        row = [f"{test_a:%Y-%m-%d} → {test_b:%Y-%m-%d}", f"{np.prod(1 + bh_daily) - 1:+.1%}"]
        for k in names:
            r = basket_daily(stats[k])
            daily[k].append(r)
            row.append(f"{np.prod(1 + r) - 1:+.1%}")
            caps[k] += [(s["total_return"], b) for s, b in zip(stats[k], bh)]
        vs = stats["vote"]
        row += [f"{np.mean([s['time_in_market'] for s in vs]):.0%}",
                str(sum(s["round_trips"] for s in vs)),
                f"{sum(s['alpha_per_year'] > 0 for s in vs)} / {len(vs)}"]
        for r in RULES:
            agree[r].append(np.mean([np.mean(v["held"] == s["held"]) for v, s in zip(vs, stats[r])]))
        rows.append(row)
        n = len(bh_daily)
        blend_pieces.append((row[0], {"vote": daily["vote"][-1][:n], "sma50": daily["sma50"][-1][:n],
                                      "B&H": bh_daily}, list(test[0].date.iloc[:n])))
        print("done", row[0], flush=True)
        test_a = test_b

    if args.cache:
        Path(args.cache).write_text(json.dumps(cache))
    print("\n## Each test piece (equal-weight 9-coin basket, after fees)\n")
    print("| Test piece | B&H basket | Vote | sma200 | sma50 | btc200 | Vote in market | "
          "Vote trades | Coins with vote alpha > 0 |")
    print("|---|---|---|---|---|---|---|---|---|")
    for row in rows:
        print("| " + " | ".join(row) + " |")

    print("\n## All test pieces glued together (one out-of-sample record)\n")
    print("| Strategy | Return | Sharpe/yr | Max drawdown | Up-capture | Down-capture | "
          "Agrees with vote |")
    print("|---|---|---|---|---|---|---|")
    for k in names + ("B&H",):
        r = np.concatenate(daily[k])
        _, ret, sh, dd = summarize(k, r)
        if k in caps:
            up = [(s, b) for s, b in caps[k] if b > 0]
            dn = [(s, b) for s, b in caps[k] if b <= 0]
            upc = sum(s for s, _ in up) / sum(b for _, b in up) if up else float("nan")
            dnc = sum(s for s, _ in dn) / sum(b for _, b in dn) if dn else float("nan")
            capt = f"{upc:.0%} | {dnc:.0%}"
        else:
            capt = "100% | 100%"
        ag = f"{np.mean(agree[k]):.0%}" if k in agree else "-"
        print(f"| {k} | {ret:+.1%} | {sh:.2f} | {dd:.1%} | {capt} | {ag} |")
    print("\nUp/down-capture: summed over every coin and test piece where that coin's buy & hold "
          "rose / fell.")
    print("\n## 50/50 blend of the vote and sma50, rebalanced monthly (research idea 39)\n")
    print(blend_table(blend_pieces))
    r = np.concatenate(daily["vote"])
    print(f"\nDeflated Sharpe of the vote (assuming {args.trials} configurations were tried): "
          f"{deflated_sharpe(r, args.trials):.0%} chance its real Sharpe is above 0 "
          f"({deflated_sharpe(r, 1):.0%} if it were the only one tried).")


if __name__ == "__main__":
    main()
