"""
report.py - How does an evolved net do on each coin, the 9-coin basket, a crash and a rally?

Usage (from the repository root):
    python neuroevo/report.py user_data/data/binance
    python neuroevo/report.py user_data/data/binance --fee 0.004 --weights my_weights.json

Prints Markdown tables (paste-able into doc/). Benchmarks in every table:
    buy & hold   = buy the coin at the start of the period and never sell
    basket       = 1/9 of the money in each coin, bought at the start and held
    cash         = do nothing: 0%
The "crash" and "rally" windows are found automatically: the worst and the best 60 days
of the basket in the out-of-sample data (validate + test), which the GA never trained on.

Abbreviations used below:
    DD       = drawdown, the drop from a previous peak
    SL       = stoploss
    alpha/yr = timing skill per year (see fitness.score)
    OOS      = out-of-sample: data the GA did not train on
"""
import argparse

import numpy as np

from fitness import KRAKEN_TAKER_FEE, STOPLOSS, backtest
from market_data import STRATEGY_DIR, load_coins, split_dates
from neuro_engine import load_weights, vote

WINDOW_DAYS = 60


def run(act, coins, fee, stoploss, cooldown_hours=0.0):
    """act(X) -> one action per candle: a single net, or a vote of several."""
    return [backtest(act(c.X), c.o, c.h, c.l, c.c, fee, stoploss, c.hours, cooldown_hours)
            for c in coins]


def basket(stats: list[dict]) -> dict:
    """Equal-weight basket: each coin gets 1/N of the money and is traded on its own."""
    n = min(len(s["equity"]) for s in stats)
    eq = np.mean([s["equity"][:n] for s in stats], axis=0)
    peak = np.maximum.accumulate(eq)
    return {"total_return": float(eq[-1] - 1),
            "buy_hold": float(np.mean([s["buy_hold"] for s in stats])),
            "max_drawdown": float(np.max(1 - eq / peak))}


def coin_table(coins, stats) -> str:
    rows = ["| Coin | Return | Buy & hold | Alpha/yr | Max DD | Round trips | SL exits | In market |",
            "|---|---|---|---|---|---|---|---|"]
    for c, s in zip(coins, stats):
        rows.append(f"| {c.name.split('/')[0]} | {s['total_return']:+.1%} | {s['buy_hold']:+.1%} | "
                    f"{s['alpha_per_year']:+.2f} | {s['max_drawdown']:.1%} | {s['round_trips']} | "
                    f"{s['stop_exits']} | {s['time_in_market']:.0%} |")
    b = basket(stats)
    rows.append(f"| **Basket** | **{b['total_return']:+.1%}** | **{b['buy_hold']:+.1%}** | "
                f"{np.mean([s['alpha_per_year'] for s in stats]):+.2f} | {b['max_drawdown']:.1%} | "
                f"{sum(s['round_trips'] for s in stats)} | {sum(s['stop_exits'] for s in stats)} | "
                f"{np.mean([s['time_in_market'] for s in stats]):.0%} |")
    return "\n".join(rows)


def find_regimes(coins, start, end) -> dict:
    """Worst and best WINDOW_DAYS of the buy & hold basket between start and end."""
    win = [c.window(start, end) for c in coins]
    n = min(len(w.c) for w in win)
    index = np.mean([w.c[:n] / w.c[0] for w in win], axis=0)    # basket value, starts at 1
    k = int(WINDOW_DAYS * 24 / coins[0].hours)            # candles in one window
    change = index[k:] / index[:-k] - 1
    dates = win[0].date
    out = {}
    for name, i in (("crash", int(np.argmin(change))), ("rally", int(np.argmax(change)))):
        out[name] = (dates.iloc[i], dates.iloc[i + k])
    return out


def summary_row(act, coins, a, b, fee, stoploss, cooldown_hours):
    """(basket return, buy & hold basket, mean alpha/yr, coins with alpha > 0) on [a, b)."""
    stats = run(act, [c.window(a, b) for c in coins], fee, stoploss, cooldown_hours)
    alphas = [s["alpha_per_year"] for s in stats]
    bk = basket(stats)
    return bk["total_return"], bk["buy_hold"], float(np.mean(alphas)), sum(x > 0 for x in alphas)


def full_report(act, coins, fee, stoploss=STOPLOSS, cooldown_hours=0.0) -> str:
    parts = []
    splits = split_dates(coins)
    periods = dict(splits)
    periods.update(find_regimes(coins, splits["validate"][0], splits["test"][1]))
    summary = ["| Period | Dates (UTC) | Net basket | Buy & hold basket | Cash | Mean alpha/yr | Coins with alpha > 0 |",
               "|---|---|---|---|---|---|---|"]
    for name, (a, b) in periods.items():
        win = [c.window(a, b) for c in coins]
        stats = run(act, win, fee, stoploss, cooldown_hours)
        bk = basket(stats)
        alphas = [s["alpha_per_year"] for s in stats]
        summary.append(f"| {name} | {a:%Y-%m-%d} → {b:%Y-%m-%d} | {bk['total_return']:+.1%} | "
                       f"{bk['buy_hold']:+.1%} | +0.0% | {np.mean(alphas):+.2f} | "
                       f"{sum(x > 0 for x in alphas)} / {len(alphas)} |")
        parts.append(f"\n### {name} ({a:%Y-%m-%d} → {b:%Y-%m-%d})\n\n{coin_table(win, stats)}\n")
    head = (f"Fee {fee:.2%} per side, stoploss {stoploss:.0%}, "
            f"cooldown after a stoploss {cooldown_hours:g} h.\n\n")
    return head + "\n".join(summary) + "\n" + "\n".join(parts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("data", nargs="+", help="folder(s) or .feather files")
    ap.add_argument("--fee", type=float, default=KRAKEN_TAKER_FEE)
    ap.add_argument("--inputs", choices=["fast", "slow"], default="fast",
                    help="fast = features.py (hours), slow = features_slow.py (days to months)")
    ap.add_argument("--candle-hours", type=int, default=1,
                    help="merge 1h candles into longer ones: 4 = 4h, 24 = daily")
    ap.add_argument("--stoploss", type=float, default=STOPLOSS, help="0 = off")
    ap.add_argument("--cooldown-hours", type=float, default=0.0)
    ap.add_argument("--weights", default=str(STRATEGY_DIR / "trader_weights.json"))
    args = ap.parse_args()
    net, genome, meta = load_weights(args.weights)
    genomes = [np.array(g) for g in meta.get("vote_genomes", [])]
    act = (lambda X: vote(net, genomes, X)) if genomes else (lambda X: net.act(genome, X))
    coins = load_coins(args.data, args.candle_hours, args.inputs)
    print(full_report(act, coins, args.fee, args.stoploss, args.cooldown_hours))


if __name__ == "__main__":
    main()
