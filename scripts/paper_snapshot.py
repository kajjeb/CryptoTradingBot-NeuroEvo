"""
paper_snapshot.py - record what every paper bot is worth right now.

Run hourly by the paper-snapshot timer (scripts/paper.sh install). Appends to
user_data/paper/snapshots.csv and coins.csv, which paper_report.py turns into the
weekly comparison. With --print-only it just shows the table (scripts/paper.sh status).

"Equity" = starting money + profit of closed trades + profit of open trades at today's
price (after the fee it would cost to sell). That is what the bot would hold in dollars
if it sold everything now.
"""
import csv
import sys
from datetime import datetime, timezone

from paper_common import BOTS, COINS, LABELS, SNAPSHOTS, api_get, starting_money

SNAP_FIELDS = ["time_utc", "bot", "equity", "start", "open_trades", "closed_trades"]
COIN_FIELDS = ["time_utc", "pair", "entry_price", "price"]


def read_bot(bot: str) -> dict:
    profit = api_get(bot, "profit")
    status = api_get(bot, "status")
    # Not the API's "starting_capital": that is the wallet times tradable_balance_ratio
    # (0.99), so it would hide the 1% kept as cash and overstate every change a little.
    start = starting_money()
    return {
        "bot": bot,
        "equity": round(start + float(profit["profit_all_coin"]), 2),
        "start": start,
        "open_trades": len(status),
        "closed_trades": int(profit["closed_trade_count"]),
        "status": status,
    }


def append(path, fields, rows):
    new = not path.exists()
    with path.open("a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        if new:
            w.writeheader()
        w.writerows(rows)


def main(print_only: bool) -> None:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")
    rows, coins = [], []
    print(f"{'bot':<44} {'equity $':>10} {'change':>8} {'open':>5} {'closed':>7}")
    for bot in BOTS:
        try:
            r = read_bot(bot)
        except Exception as e:  # a bot that is down must not stop the others' snapshot
            print(f"{LABELS[bot]:<44} not answering ({e.__class__.__name__})")
            continue
        r["time_utc"] = now
        rows.append(r)
        print(f"{LABELS[bot]:<44} {r['equity']:>10.2f} {r['equity'] / r['start'] - 1:>+8.2%}"
              f" {r['open_trades']:>5} {r['closed_trades']:>7}")
        if bot == "buyhold":   # its open trades give each coin's buy & hold result
            coins = [{"time_utc": now, "pair": t["pair"], "entry_price": t["open_rate"],
                      "price": t["current_rate"]} for t in r["status"]]
    if not print_only and rows:
        SNAPSHOTS.parent.mkdir(parents=True, exist_ok=True)
        append(SNAPSHOTS, SNAP_FIELDS, rows)
        append(COINS, COIN_FIELDS, coins)


if __name__ == "__main__":
    main("--print-only" in sys.argv)
