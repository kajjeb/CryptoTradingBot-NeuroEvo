"""
new_data_test.py - Run the frozen procedure on data no choice was ever made on.

Everything before this (doc/trial-log.md, 46 trials) was chosen while looking at the same
2023-2026 data of the same 9 coins. This script asks the same questions on data from Binance's
archive (neuroevo/binance_archive.py) that none of those choices saw:

  Part A  2019-04 → 2022-12: the frozen walk-forward recipe (15 seeds, fee 0 while evolving,
          4-month validate and test pieces, expanding window) re-evolved on the 6 coins that
          existed then (BTC ETH BNB XRP ADA LINK). Covers the 2020 crash, the 2021 bull run,
          the 2022 bear. Tested on those 6 coins, on 8 coins it never trained on, and on two
          coins that died: LUNA (May 2022) and FTT (Nov 2022).
  Part B  2024-04 → 2026-10: the round 1 walk-forward nets (walk_forward.py --cache, trained
          on our 9 coins) on the 8 unseen coins and FTT.

Variants, all fixed before this data was looked at:
    vote      all-or-nothing vote (the running neuroevo-slow paper bot)
    voltarget + volatility-targeted stake (trial 43)
    minhold   + 7-day minimum hold (trial 45): the frozen candidate, NeuroEvoSlowVolStrategy
    gated     minhold + new entries only when the 30-day efficiency ratio is at least its own
              1-year median (trial 46, pre-registered)
    sma50     benchmark: hold while above the 50-day average (same stop and cooldown)
    mixed3    Karl's mixed vote (trial 47): three different voters, one vote each, in when at
              least 2 say in: the 15-net vote (as ONE voter), the 50-day rule, a breakout rule
              (in at a close above the previous 50 days' highest close, out below the previous
              20 days' lowest)
    mixedw    the same voters, the nets weighted 1/2 and each rule 1/4 (trial 48)
    regime    mixed3 while Bitcoin is above its 200-day average, the 15-net vote alone
              otherwise (trial 49)
    reentry20 the vote, but after any exit a coin is bought again only on a close above its
              previous 20 days' highest close (trial 50)
    mixed4    4 voters: the 15-net vote, a second 15-net vote on inputs with every lookback x3
              (evolved by the same recipe), sma50, breakout; in at 3 of 4, out at 1 of 4 or
              fewer, otherwise keep (trial 51). Where the x3 family has no nets yet (too
              little history for its 400-day average), the other 3 vote, 2 of 3

Usage (from the repository root; Part A evolves 11 x 15 nets, about 15 minutes):
    python neuroevo/new_data_test.py --archive user_data/data/binance-archive \
        --current user_data/data/binance --cache-a wf_old.json --cache-b wf.json

Abbreviations used below:
    ER       = Kaufman efficiency ratio: |close(t) - close(t-30)| / sum of the 30 daily
               |close changes|; 1 = a straight line, near 0 = choppy
    PSR      = probabilistic Sharpe ratio: the deflated Sharpe with 1 trial (no luck penalty),
               fair here because this data was never used to choose
    B&H, Sharpe, capture, alpha, regime: see walk_forward.py and skill_checks.py
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from evolve import evolve_champion
from fitness import KRAKEN_MAKER_FEE, STOPLOSS, backtest
from market_data import make_coin, read_candles
from features_slow import SLOW_FEATURE_NAMES  # noqa: E402  (path set by market_data)
from neuro_engine import Net, vote
from stake_variants import MIN_HOLD_DAYS, daily_returns, trade_stake
from walk_forward import STEP, basket_daily, blend_table, deflated_sharpe, summarize

TRAIN = ["BTC", "ETH", "BNB", "XRP", "ADA", "LINK"]
UNSEEN = ["LTC", "DOT", "ATOM", "DOGE", "TRX", "BCH", "XLM", "ETC"]
DEAD = ["LUNA", "FTT"]
CUT_AFTER = {"LUNA": "2022-05-13 00:00"}       # the file has the NEW LUNA after this
VARIANTS = ("vote", "voltarget", "minhold", "gated", "sma50", "mixed3", "mixedw", "regime",
            "reentry20", "mixed4")
# Round 9 (trials 52-53): the re-entry rule on sma50, and other re-entry lookbacks (days).
ROUND9 = ("vote", "sma50", "reentry20", "sma50re20", "re10", "re15", "re30", "re50")
# Round 11 (trial 54): the plain vote with its stake cut, per coin and test piece, to reentry20's
# time in market (stake = reentry20 exposure / vote exposure), to see if the filter is more than
# a smaller stake. Uses the answer it is compared with, so it is a baseline, not a strategy.
ROUND11 = ("vote", "sma50", "reentry20", "votescaled")
REENTRY_LOOKBACKS = (10, 15, 20, 30, 50)
MIXED_WEIGHTS = {"mixed3": (1 / 3, 1 / 3, 1 / 3), "mixedw": (1 / 2, 1 / 4, 1 / 4)}  # nets, sma50, breakout
MIN_DAYS = 30                                  # a coin needs this many days in a window


def load_daily(archive: Path, current: Path) -> dict:
    """Daily candles per coin: archive up to 2022-11-30, then our usual file if we have one."""
    out = {}
    for f in sorted(archive.glob("*-1h.feather")):
        coin = f.name.split("_")[0]
        df = read_candles(f, 24)
        cur = current / f.name
        if cur.exists():
            df = pd.concat([df[df["date"] < "2022-12-01"], read_candles(cur, 24)])
        if coin in CUT_AFTER:  # noqa: SIM102
            df = df[df["date"] <= pd.Timestamp(CUT_AFTER[coin], tz="UTC")]
        out[coin] = df.drop_duplicates("date").sort_values("date").reset_index(drop=True)
    for f in sorted(current.glob("*-1h.feather")):       # our coins with no archive (SOL, AVAX, HBAR)
        coin = f.name.split("_")[0]
        if coin not in out:
            out[coin] = read_candles(f, 24)
    return out


def stance(actions) -> np.ndarray:
    """1 while a voter wants to be in, 0 while it wants to be out: BUY turns it on, SELL off,
    HOLD keeps the last one (starts out)."""
    out, cur = np.zeros(len(actions)), 0.0
    for t, a in enumerate(actions):
        cur = 1.0 if a == 0 else 0.0 if a == 2 else cur
        out[t] = cur
    return out


def breakout_state(close: pd.Series) -> pd.Series:
    """In after a close above the previous 50 days' highest close, out after a close below the
    previous 20 days' lowest close (a classic channel breakout, fixed before testing)."""
    hi, lo = close.shift(1).rolling(50).max(), close.shift(1).rolling(20).min()
    sig = pd.Series(np.where(close > hi, 0, np.where(close < lo, 2, 1)), index=close.index)
    return pd.Series(stance(sig.to_numpy()), index=close.index)


def mixed_actions(net_acts, sma_in, bo_in, weights):
    """Weighted vote of the three voters' stances: BUY above 1/2, SELL below, else HOLD."""
    w1, w2, w3 = weights
    score = w1 * stance(net_acts) + w2 * sma_in + w3 * bo_in
    return np.where(score > 0.5 + 1e-9, 0, np.where(score < 0.5 - 1e-9, 2, 1))


def efficiency_gate(close: pd.Series) -> pd.Series:
    """True where the 30-day efficiency ratio is at least its own median of the past year."""
    er = close.diff(30).abs() / close.diff().abs().rolling(30).sum()
    return er >= er.rolling(365, min_periods=180).median()


def run_coin(net, champs, w, target, vol, gate, sma_up, fee, bo=None, btc_up=None,
             hi=None, acts3=None):
    """{variant: (daily returns, stake-weighted held, entry candle indexes)} for one coin window."""
    sl, cd = STOPLOSS, 24
    acts = vote(net, champs, w.X)
    v = vol.reindex(w.date).to_numpy()
    stake_w = np.minimum(1.0, target / v)
    out = {}

    def entries(held):
        return [t - 1 for t in range(1, len(held)) if held[t] and not held[t - 1]]

    base = backtest(acts, w.o, w.h, w.l, w.c, fee, sl, w.hours, cd)
    out["vote"] = (daily_returns(base), base["held"], entries(base["held"]))
    s = trade_stake(base, stake_w)
    out["voltarget"] = (daily_returns(base, s), base["held"] * s, entries(base["held"]))
    mh = backtest(acts, w.o, w.h, w.l, w.c, fee, sl, w.hours, cd, MIN_HOLD_DAYS * 24)
    s = trade_stake(mh, stake_w)
    out["minhold"] = (daily_returns(mh, s), mh["held"] * s, entries(mh["held"]))
    gated = acts.copy()
    gated[(acts == 0) & ~gate.reindex(w.date).fillna(False).to_numpy(bool)] = 1   # BUY -> HOLD
    gt = backtest(gated, w.o, w.h, w.l, w.c, fee, sl, w.hours, cd, MIN_HOLD_DAYS * 24)
    s = trade_stake(gt, stake_w)
    out["gated"] = (daily_returns(gt, s), gt["held"] * s, entries(gt["held"]))
    rule = np.where(sma_up.reindex(w.date).fillna(False).to_numpy(bool), 0, 2)
    sm = backtest(rule, w.o, w.h, w.l, w.c, fee, sl, w.hours, cd)
    out["sma50"] = (daily_returns(sm), sm["held"], entries(sm["held"]))
    sma_in = sma_up.reindex(w.date).fillna(False).to_numpy(float)
    bo_in = bo.reindex(w.date).fillna(0).to_numpy(float)
    for k, wts in MIXED_WEIGHTS.items():
        mx = backtest(mixed_actions(acts, sma_in, bo_in, wts), w.o, w.h, w.l, w.c, fee, sl, w.hours, cd)
        out[k] = (daily_returns(mx), mx["held"], entries(mx["held"]))
    up = btc_up.reindex(w.date).fillna(False).to_numpy(bool)
    rg = np.where(up, mixed_actions(acts, sma_in, bo_in, MIXED_WEIGHTS["mixed3"]), acts)
    rt = backtest(rg, w.o, w.h, w.l, w.c, fee, sl, w.hours, cd)
    out["regime"] = (daily_returns(rt), rt["held"], entries(rt["held"]))
    for L, h in hi.items():
        ok = h.reindex(w.date).fillna(False).to_numpy(bool)
        re = backtest(acts, w.o, w.h, w.l, w.c, fee, sl, w.hours, cd, reentry_ok=ok)
        out["reentry20" if L == 20 else f"re{L}"] = (daily_returns(re), re["held"], entries(re["held"]))
    vote_in, re_in = base["held"].mean(), out["reentry20"][1].mean()
    f = re_in / vote_in if vote_in > 0 else 0.0
    out["votescaled"] = (daily_returns(base) * f, base["held"] * f, entries(base["held"]))
    ok = hi[20].reindex(w.date).fillna(False).to_numpy(bool)
    sr = backtest(rule, w.o, w.h, w.l, w.c, fee, sl, w.hours, cd, reentry_ok=ok)
    out["sma50re20"] = (daily_returns(sr), sr["held"], entries(sr["held"]))
    if acts3 is None:     # x3 family not available yet (too little history): the 3 others, 2 of 3
        m4 = mixed_actions(acts, sma_in, bo_in, MIXED_WEIGHTS["mixed3"])
    else:
        score = (stance(acts) + stance(acts3) + sma_in + bo_in) / 4
        m4 = np.where(score >= 0.75, 0, np.where(score <= 0.25, 2, 1))
    mx = backtest(m4, w.o, w.h, w.l, w.c, fee, sl, w.hours, cd)
    out["mixed4"] = (daily_returns(mx), mx["held"], entries(mx["held"]))
    return out


def report(title, pieces, regime, trials_note=True):
    """pieces: list of (a, b, {coin: {variant: (r, held, entries)}}, {coin: (dates, closes)})."""
    print(f"\n### {title}\n")
    print("| Test piece | Coins | B&H | " + " | ".join(VARIANTS) + " |")
    print("|---|---|---|" + "---|" * len(VARIANTS))
    glued = {k: [] for k in VARIANTS + ("B&H",)}
    caps = {k: [] for k in VARIANTS}
    reg = {k: {"s": [], "b": [], "h": [], "e": 0} for k in VARIANTS}
    trips = {k: 0 for k in VARIANTS}
    blend_pieces = []
    for a, b, per, px in pieces:
        if not per:
            continue
        bh = basket_daily([{"equity": c / c[0]} for _, c in px.values()])
        glued["B&H"].append(bh)
        row = [f"{a:%Y-%m-%d} → {b:%Y-%m-%d}", str(len(per)), f"{np.prod(1 + bh) - 1:+.1%}"]
        for k in VARIANTS:
            eqs = [{"equity": np.cumprod(1 + per[c][k][0])} for c in per]
            r = basket_daily(eqs)
            glued[k].append(r)
            row.append(f"{np.prod(1 + r) - 1:+.1%}")
            for c in per:
                d, cl = px[c]
                rr, held, ent = per[c][k]
                caps[k].append((np.prod(1 + rr) - 1, cl[-1] / cl[0] - 1))
                lab = regime.reindex(d).to_numpy()
                mkt = np.concatenate(([0.0], cl[1:] / cl[:-1] - 1))
                m = lab == "sideways"
                reg[k]["s"] += list(rr[m])
                reg[k]["b"] += list(mkt[m])
                reg[k]["h"] += list(held[m])
                reg[k]["e"] += sum(1 for e in ent if e >= 0 and lab[e] == "sideways")
                trips[k] += len(ent)
        print("| " + " | ".join(row) + " |")
        n = len(bh)
        dates = list(next(iter(px.values()))[0].iloc[:n])
        blend_pieces.append((row[0], {"vote": glued["vote"][-1][:n], "sma50": glued["sma50"][-1][:n],
                                      "B&H": bh}, dates))
    print("\n| Variant | Return | Sharpe/yr | Max drawdown | Worst piece | Up-capture | Down-capture | "
          "Round trips | Sideways entries | Sideways alpha/yr | PSR |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    for k in VARIANTS + ("B&H",):
        r = np.concatenate(glued[k])
        _, ret, sh, dd = summarize(k, r)
        worst = min(np.prod(1 + p) - 1 for p in glued[k])
        if k == "B&H":
            print(f"| B&H basket | {ret:+.1%} | {sh:.2f} | {dd:.1%} | {worst:+.1%} | 100% | 100% | 0 | - | - | - |")
            continue
        up = [(s, x) for s, x in caps[k] if x > 0]
        dn = [(s, x) for s, x in caps[k] if x <= 0]
        upc = sum(s for s, _ in up) / sum(x for _, x in up) if up else float("nan")
        dnc = sum(s for s, _ in dn) / sum(x for _, x in dn) if dn else float("nan")
        s, bb, h = (np.array(reg[k][q]) for q in ("s", "b", "h"))
        alpha = (s.mean() - h.mean() * bb.mean()) * 365 if len(s) else float("nan")
        print(f"| {k} | {ret:+.1%} | {sh:.2f} | {dd:.1%} | {worst:+.1%} | {upc:.0%} | {dnc:.0%} | {trips[k]} | "
              f"{reg[k]['e']} | {alpha:+.0%} | {deflated_sharpe(r, 1):.0%} |")
    print("\n50/50 blend of the vote and sma50, rebalanced monthly (research idea 39):\n")
    print(blend_table(blend_pieces))
    return {k: np.concatenate(v) for k, v in glued.items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--archive", required=True)
    ap.add_argument("--current", required=True)
    ap.add_argument("--cache-a", required=True, help="Part A genomes (created if missing)")
    ap.add_argument("--cache-b", required=True, help="walk_forward.py --cache file (Part B)")
    ap.add_argument("--cache-x3", required=True, help="genomes of the x3 net family (created if missing)")
    ap.add_argument("--seeds", type=int, default=15)
    ap.add_argument("--seed", type=int, default=100)
    ap.add_argument("--fee", type=float, default=KRAKEN_MAKER_FEE)
    ap.add_argument("--trials", type=int, default=53, help="trial count for the deflated Sharpe")
    ap.add_argument("--round9", action="store_true", help="report the round 9 variants (trials 52-53)")
    ap.add_argument("--round11", action="store_true", help="report the round 11 variants (trial 54)")
    args = ap.parse_args()
    global VARIANTS
    if args.round9:
        VARIANTS = ROUND9
    if args.round11:
        VARIANTS = ROUND11

    daily = load_daily(Path(args.archive), Path(args.current))
    btc = daily["BTC"]
    coins = {k: make_coin(f"{k}/USDT", df, 24, "slow", btc) for k, df in daily.items()}
    vol = {k: np.log(df.set_index("date")["close"]).diff().rolling(30).std() for k, df in daily.items()}
    gate = {k: efficiency_gate(df.set_index("date")["close"]) for k, df in daily.items()}
    sma_up = {k: (lambda s: s > s.rolling(50).mean())(df.set_index("date")["close"])
              for k, df in daily.items()}
    bo = {k: breakout_state(df.set_index("date")["close"]) for k, df in daily.items()}
    hi = {k: {L: (lambda c: c > c.shift(1).rolling(L).max())(df.set_index("date")["close"])
              for L in REENTRY_LOOKBACKS} for k, df in daily.items()}
    coins3 = {k: make_coin(f"{k}/USDT", df, 24, "slow3", btc) for k, df in daily.items()}
    bc = btc.set_index("date")["close"]
    btc_up = bc > bc.rolling(200).mean()
    b_close = btc.set_index("date")["close"]
    b90 = b_close / b_close.shift(90) - 1
    regime = pd.Series(np.where(b90 > 0.2, "bull", np.where(b90 < -0.2, "bear", "sideways")),
                       index=b_close.index)
    net = Net([len(SLOW_FEATURE_NAMES), 6, 3])

    def target_before(a, names):
        v = pd.concat([vol[n] for n in names], axis=1)
        return float(np.nanmedian(v[v.index < a].to_numpy()))

    def evolve_x3(key, a, train_names, cache):
        """The second, slower net family: same recipe on the x3 inputs, cached like the first."""
        if key not in cache:
            first3 = min(coins3[n].date.iloc[0] for n in train_names)
            va = a - STEP
            tr = [coins3[n].window(first3, va) for n in train_names]
            vl = [coins3[n].window(va, a) for n in train_names]
            keep = [k for k, (t, v) in enumerate(zip(tr, vl)) if len(t.c) >= 90 and len(v.c) >= MIN_DAYS]
            if not keep:                    # not enough history yet for the x3 inputs
                cache[key] = []
                return []
            cache[key] = [evolve_champion(net, [tr[k] for k in keep], [vl[k] for k in keep], 0.0,
                                          STOPLOSS, 24, 90, "spread", 60, 80, args.seed + s)["g"].tolist()
                          for s in range(args.seeds)]
            Path(args.cache_x3).write_text(json.dumps(cache))
            print("evolved x3", key, flush=True)
        return [np.array(g) for g in cache[key]]

    cache_x3 = json.loads(Path(args.cache_x3).read_text()) if Path(args.cache_x3).exists() else {}
    disagree = {}

    def evaluate(a, b, champs, names, train_names, champs3):
        target = target_before(a, train_names)
        per, px = {}, {}
        for n in names:
            w = coins[n].window(a, b)
            if len(w.c) < MIN_DAYS:
                continue
            w3 = coins3[n].window(a, b)
            acts3 = None                                       # no x3 nets for this period
            if champs3 and len(w3.c):
                acts3 = np.full(len(w.c), 1)                   # HOLD where x3 inputs aren't ready
                pos = pd.Index(w.date).get_indexer(w3.date)
                acts3[pos[pos >= 0]] = vote(net, champs3, w3.X)[pos >= 0]
            lab = regime.reindex(w.date).to_numpy() == "sideways"
            if acts3 is not None:
                d = disagree.setdefault(str(a.year >= 2024), [0, 0])
                d[0] += int((stance(vote(net, champs, w.X)) != stance(acts3))[lab].sum())
                d[1] += int(lab.sum())
            per[n] = run_coin(net, champs, w, target, vol[n], gate[n], sma_up[n], args.fee, bo[n], btc_up,
                              hi[n], acts3)
            px[n] = (w.date, w.c)
        return per, px

    # Part A: re-evolve on the old data
    cache_a = json.loads(Path(args.cache_a).read_text()) if Path(args.cache_a).exists() else {}
    first = min(coins[n].date.iloc[0] for n in TRAIN)
    pieces = {"trained": [], "unseen": [], "dead": []}
    a = pd.Timestamp("2019-04-01", tz="UTC")
    end_a = pd.Timestamp("2022-12-01", tz="UTC")
    while a < end_a:
        b, va = min(a + STEP, end_a), a - STEP
        key = f"{a:%Y-%m-%d}"
        if key not in cache_a:
            tr = [coins[n].window(first, va) for n in TRAIN]
            vl = [coins[n].window(va, a) for n in TRAIN]
            keep = [k for k, (t, v) in enumerate(zip(tr, vl)) if len(t.c) >= 90 and len(v.c) >= MIN_DAYS]
            tr, vl = [tr[k] for k in keep], [vl[k] for k in keep]
            cache_a[key] = [evolve_champion(net, tr, vl, 0.0, STOPLOSS, 24, 90, "spread", 60, 80,
                                            args.seed + s)["g"].tolist() for s in range(args.seeds)]
            Path(args.cache_a).write_text(json.dumps(cache_a))
            print("evolved", key, flush=True)
        champs = [np.array(g) for g in cache_a[key]]
        champs3 = evolve_x3(key, a, TRAIN, cache_x3)
        for name, names in (("trained", TRAIN), ("unseen", UNSEEN), ("dead", DEAD)):
            per, px = evaluate(a, b, champs, names, TRAIN, champs3)
            pieces[name].append((a, b, per, px))
        a = b

    for name, (a0, b0) in (("2019-04 → 2022-12", ("2019-04-01", "2022-12-01")),
                           ("2024-04 → 2026-12", ("2024-04-01", "2026-12-07"))):
        m = btc_up[(btc_up.index >= a0) & (btc_up.index < b0)]
        print(f"BTC above its 200-day average {m.mean():.0%} of days in {name}, "
              f"{int((m != m.shift()).sum() - 1)} switches")
    print("## Part A: 2019-04 → 2022-12, re-evolved on the 6 old coins every 4 months")
    report("A1. The 6 coins it trained on (new years)", pieces["trained"], regime)
    report("A2. 8 coins it never trained on", pieces["unseen"], regime)
    report("A3. Dead coins: LUNA and FTT", pieces["dead"], regime)
    dead_cols = [k for k in ("vote", "minhold", "gated", "sma50", "mixed3", "reentry20", "sma50re20")
                 if k in VARIANTS]
    print("\nDead coins, piece by piece:\n\n| Coin | Test piece | B&H | " + " | ".join(dead_cols) + " |"
          "\n|---|---|---|" + "---|" * len(dead_cols))
    for a, b, per, px in pieces["dead"]:
        for c in per:
            cl = px[c][1]
            vals = [f"{np.prod(1 + per[c][k][0]) - 1:+.1%}" for k in dead_cols]
            print(f"| {c} | {a:%Y-%m-%d} → {b:%Y-%m-%d} | {cl[-1] / cl[0] - 1:+.1%} | " + " | ".join(vals) + " |")

    # Part B: the round 1 walk-forward nets on unseen coins
    cache_b = json.loads(Path(args.cache_b).read_text())
    nine = ["BTC", "ETH", "BNB", "XRP", "ADA", "LINK", "SOL", "AVAX", "HBAR"]
    end_b = min(coins[n].date.iloc[-1] for n in UNSEEN) + pd.Timedelta(days=1)
    pb = []
    for key in sorted(cache_b):
        a = pd.Timestamp(key, tz="UTC")
        b = min(a + STEP, end_b)
        if b - a < pd.Timedelta(days=MIN_DAYS):
            continue
        champs = [np.array(g) for g in cache_b[key]]
        champs3 = evolve_x3("C" + key, a, nine, cache_x3)
        per, px = evaluate(a, b, champs, UNSEEN + ["FTT"], nine, champs3)
        pb.append((a, b, per, px))
    pc = []
    for key in sorted(cache_b):
        a = pd.Timestamp(key, tz="UTC")
        b = min(a + STEP, max(coins[n].date.iloc[-1] for n in nine) + pd.Timedelta(days=1))
        champs = [np.array(g) for g in cache_b[key]]
        per, px = evaluate(a, b, champs, nine, nine, evolve_x3("C" + key, a, nine, cache_x3))
        pc.append((a, b, per, px))
    print("\n## Part C: round 1 walk-forward nets on our 9 coins (the data every choice was made on)")
    gc = report("C. Our 9 coins, 2024-04 → 2026-12", pc, regime)
    print("\n## Part B: round 1 walk-forward nets (trained on our 9 coins) on 8 unseen coins + FTT")
    gb = report("B. Unseen coins, 2024-04 → 2026-10", pb, regime)
    # Deflated Sharpe at the trial count so far, on C and B together: both start 2024-04-01, so
    # day t is the same date in both; average the two baskets day by day over their common days.
    print(f"\nDeflated Sharpe at {args.trials} trials (C, B, and C+B averaged day by day):\n")
    print("| Variant | DSR C | DSR B | DSR C+B | PSR C+B |\n|---|---|---|---|---|")
    for k in VARIANTS:
        n = min(len(gc[k]), len(gb[k]))
        cb = (gc[k][:n] + gb[k][:n]) / 2
        print(f"| {k} | {deflated_sharpe(gc[k], args.trials):.0%} | {deflated_sharpe(gb[k], args.trials):.0%} | "
              f"{deflated_sharpe(cb, args.trials):.0%} | {deflated_sharpe(cb, 1):.0%} |")
    for k, (x, n) in disagree.items():
        print(f"\nx3 nets vs daily nets, sideways days {'2024-26' if k == 'True' else '2019-22'}: "
              f"disagree on {x / max(n, 1):.0%} of {n} coin-days")


if __name__ == "__main__":
    main()
