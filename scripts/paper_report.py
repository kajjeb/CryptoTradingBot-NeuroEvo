"""
paper_report.py - comparison of the paper bots, from the hourly snapshots.

Full report: every Monday 08:00 (the computer's local time) by the paper-report timer, or any
time with `scripts/paper.sh report`. Writes user_data/paper/reports/<date>.md.
Short summary (--summary): every morning 05:20 by the paper-summary timer (posted at 05:30), or
`scripts/paper.sh summary`. One line per bot, no backtests; writes summary-<date>.md.
If publishing is set up (`scripts/paper.sh publish-setup`), paper.sh also pushes both
to the repo's paper-reports branch so they can be read away from that computer.

Columns:
    value now     = what the bot's starting money is worth now, in US dollars
    since start   = equity now / starting money - 1
    last 24 h     = equity now / equity 24 hours ago - 1
    last 7 days   = equity now / equity 7 days ago - 1
    max drawdown  = worst drop from a previous high, over the whole paper trade
    in market     = average share of the 9 coin slots holding a coin over the last 7 days
    trades        = closed round trips (a buy and its sell) since the start
    backtest      = Freqtrade's backtest of the same strategy over the same dates
    gap           = paper result minus backtest result; big gaps mean the backtest
                    misses something real (see paper_gap.py)
The 50/50 blend is not a bot: it is half the basket's result plus half NeuroEvo's,
computed here from their snapshots (report idea 16: a bot can earn its place as crash
protection without beating buy & hold).

A day of paper trading is pure noise, and a few weeks is far too short to prove skill: one good or bad week is
mostly luck. Read the table as "is anything broken, and is anything clearly worse".
"""
import sys
from datetime import timedelta

import pandas as pd

import paper_gap
from paper_common import BOTS, COINS, LABELS, PAPER_DIR, SNAPSHOTS

SLOTS = 9   # max_open_trades: one slot per coin


def equity_table() -> pd.DataFrame:
    """Hours x bots table of equity divided by starting money (1.00 = break-even)."""
    snap = pd.read_csv(SNAPSHOTS, parse_dates=["time_utc"])
    snap["growth"] = snap["equity"] / snap["start"]
    wide = snap.pivot_table(index="time_utc", columns="bot", values="growth")
    if {"buyhold", "neuroevo"} <= set(wide.columns):
        wide["blend"] = 0.5 * wide["buyhold"] + 0.5 * wide["neuroevo"]
    return wide, snap


def backtests(since: str) -> dict:
    """Backtest result per bot over the paper period; a failure only loses that column."""
    out = {}
    try:
        paper_gap.update_kraken_candles(paper_gap.pairs())
    except Exception as e:
        print(f"Could not update Kraken candles ({e}); backtest column skipped")
        return out
    for bot in BOTS:
        try:
            out[bot] = paper_gap.backtest_return(bot, since)
        except Exception as e:
            print(f"Backtest of {bot} failed: {e}")
    return out


def change_since(g: pd.Series, when) -> float:
    """Growth from the last snapshot at or before `when` until now (from the start if
    the bot is younger than that)."""
    past = g[g.index <= when]
    return g.iloc[-1] / (past.iloc[-1] if len(past) else 1.0) - 1


def bot_rows(wide: pd.DataFrame, snap: pd.DataFrame, bt: dict) -> list[str]:
    now = wide.index.max()
    start_money = float(snap["start"].iloc[0])   # every bot starts with the same amount
    week_ago = now - timedelta(days=7)
    rows = []
    for bot in [b for b in LABELS if b in wide.columns]:
        g = wide[bot].dropna()
        if g.empty:
            continue
        day = change_since(g, now - timedelta(days=1))
        week = change_since(g, week_ago)
        drawdown = (g / g.cummax() - 1).min()
        mine = snap[(snap["bot"] == bot) & (snap["time_utc"] > week_ago)]
        in_mkt = f"{mine['open_trades'].mean() / SLOTS:.0%}" if len(mine) else "-"
        trades = str(int(mine["closed_trades"].iloc[-1])) if len(mine) else "-"
        if bot in bt:
            gap = f"{bt[bot]:+.2%} | {g.iloc[-1] - 1 - bt[bot]:+.2%}"
        else:
            gap = "- | -"
        rows.append(f"| {LABELS[bot]} | ${g.iloc[-1] * start_money:,.2f} | {g.iloc[-1] - 1:+.2%} | {day:+.2%} | {week:+.2%} "
                    f"| {drawdown:.2%} "
                    f"| {in_mkt} | {trades} | {gap} |")
    return rows


def coin_rows() -> list[str]:
    if not COINS.exists():
        return []
    coins = pd.read_csv(COINS, parse_dates=["time_utc"])
    week_ago = coins["time_utc"].max() - timedelta(days=7)
    rows = []
    for pair, c in sorted(coins.groupby("pair"), key=lambda x: x[0]):
        last = c.iloc[-1]
        past = c[c["time_utc"] <= week_ago]
        # "-" until the paper trade is a week old
        week = f"{last['price'] / past['price'].iloc[-1] - 1:+.2%}" if len(past) else "-"
        rows.append(f"| {pair} | {last['price'] / last['entry_price'] - 1:+.2%} | {week} |")
    return rows


def summary(wide: pd.DataFrame, snap: pd.DataFrame) -> str:
    """A few lines for a phone: each bot's dollars now, change since start and over the
    last 24 hours, and coins held."""
    now = wide.index.max()
    start_money = float(snap["start"].iloc[0])   # every bot starts with the same amount
    lines = [f"Paper trade, {now:%Y-%m-%d} (day {(now - wide.index.min()).days}): "
             f"value of ${start_money:,.0f} now (since start) / last 24 h / coins held now"]
    for bot in [b for b in LABELS if b in wide.columns]:
        g = wide[bot].dropna()
        if g.empty:
            continue
        mine = snap[snap["bot"] == bot]
        held = f"{int(mine['open_trades'].iloc[-1])}/{SLOTS}" if len(mine) else "-"
        # A bot that stopped answering keeps its last snapshot; say so instead of showing
        # old numbers as if they were fresh
        stale = "  (NOT ANSWERING since " + f"{mine['time_utc'].max():%b %d %H:%M} UTC)" \
            if len(mine) and mine["time_utc"].max() < now - timedelta(hours=3) else ""
        lines.append(f"- {LABELS[bot]}: ${g.iloc[-1] * start_money:,.0f} ({g.iloc[-1] - 1:+.1%}) / "
                     f"{change_since(g, now - timedelta(days=1)):+.1%} / {held}{stale}")
    # snapshot times are written in UTC without a zone marker, so compare with UTC now
    if now < pd.Timestamp.now(tz="UTC").tz_localize(None) - timedelta(hours=3):
        lines.append(f"Warning: newest snapshot is from {now:%Y-%m-%d %H:%M} UTC; "
                     "the computer may have been off or asleep, or a bot down.")
    return "\n".join(lines) + "\n"


def main() -> None:
    wide, snap = equity_table()
    if "--summary" in sys.argv:
        text = summary(wide, snap)
        out = PAPER_DIR / "reports" / f"summary-{wide.index.max():%Y-%m-%d}.md"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text)
        print(text)
        return
    start, now = wide.index.min(), wide.index.max()
    bt = backtests(f"{start:%Y%m%d}")
    lines = [
        f"# Paper trade report, {now:%Y-%m-%d}",
        "",
        f"Running since {start:%Y-%m-%d %H:%M} UTC ({(now - start).days} days), "
        f"Kraken prices, fake money, Kraken's fee on every buy and sell.",
        "",
        "## Bots",
        "| Bot | Value now | Since start | Last 24 h | Last 7 days | Max drawdown | In market (7 d) "
        "| Trades | Backtest, same dates | Gap |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        *bot_rows(wide, snap, bt),
    ]
    if {"neuroevo", "buyhold"} <= set(wide.columns):
        gap = wide["neuroevo"].iloc[-1] - wide["buyhold"].iloc[-1]
        lines += ["", f"NeuroEvo minus the basket since start: {gap:+.2%} points "
                      f"({'ahead' if gap > 0 else 'behind'})."]
    coins = coin_rows()
    if coins:
        lines += ["", "## Buy & hold per coin (price change, before fees)",
                  "| Coin | Since start | Last 7 days |", "|---|---:|---:|", *coins]
    lines += ["", "One day is noise and a few weeks is too short to show skill; look for broken bots and big gaps."]
    text = "\n".join(lines) + "\n"
    out = PAPER_DIR / "reports" / f"{now:%Y-%m-%d}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text)
    print(text)
    print(f"(saved to {out.relative_to(PAPER_DIR.parent.parent)})")


if __name__ == "__main__":
    main()
