"""
paper_gap.py - backtest each paper bot over the paper-trade period, for the weekly
"backtest vs paper" gap.

Why: a 2026 study of 32 methods (arXiv 2609.34510, see the research report) found that
paper trading predicts live results far better than backtests. If a strategy's backtest
over the very same weeks differs a lot from its paper result, the backtest is missing
something real (fills, prices, timing), and every older backtest of it is suspect too.

Steps:
  1. Top up Kraken candles (1h and 1d) in user_data/data/kraken/. Kraken's API only
     serves the latest 720 candles, so we save them every week and keep appending;
     that way the history covers the whole paper trade.
  2. Run Freqtrade's backtest for each bot's strategy, same configs and fee, from the
     paper trade's first day until now.

Abbreviations:
    ccxt          = CryptoCurrency eXchange Trading library (comes with Freqtrade)
    feather       = the binary table format Freqtrade stores candles in
    timerange     = Freqtrade date filter "YYYYMMDD-" = from that day until now
    profit_total  = Freqtrade's total backtest profit as a fraction (0.05 = +5%)
"""
import ccxt
import pandas as pd

from paper_common import PROJECT

TIMEFRAMES = ("1h", "1d")
DATA_DIR = PROJECT / "user_data" / "data" / "kraken"


def paper_configs() -> list[str]:
    # Not the bot's own file: its api_server part (port only) fails Freqtrade's config
    # check when no password is loaded. The strategy name is passed separately.
    return [str(PROJECT / "config" / p) for p in ("config.example.json", "paper/common.json")]


def bot_strategy(bot: str) -> str:
    import json
    return json.loads((PROJECT / "config" / "paper" / f"{bot}.json").read_text())["strategy"]


def update_kraken_candles(pairs: list[str]) -> None:
    kraken = ccxt.kraken()
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    for pair in pairs:
        for tf in TIMEFRAMES:
            rows = kraken.fetch_ohlcv(pair, tf, limit=720)
            new = pd.DataFrame(rows[:-1],  # the last candle is still forming: skip it
                               columns=["date", "open", "high", "low", "close", "volume"])
            new["date"] = pd.to_datetime(new["date"], unit="ms", utc=True)
            path = DATA_DIR / f"{pair.replace('/', '_')}-{tf}.feather"
            if path.exists():
                new = pd.concat([pd.read_feather(path), new])
            new = new.drop_duplicates("date", keep="last").sort_values("date")
            new.reset_index(drop=True).to_feather(path)


def backtest_return(bot: str, since: str) -> float:
    """Total backtest profit (fraction) of one bot's strategy from `since` (YYYYMMDD)."""
    from freqtrade.configuration import Configuration
    from freqtrade.enums import RunMode
    from freqtrade.optimize.backtesting import Backtesting

    args = {"config": paper_configs(), "strategy": bot_strategy(bot), "timerange": f"{since}-", "export": "none",
            "user_data_dir": str(PROJECT / "user_data")}
    config = Configuration(args, RunMode.BACKTEST).get_config()
    bt = Backtesting(config)
    bt.start()
    strategy = config["strategy"]
    return float(bt.results["strategy"][strategy]["profit_total"])


def pairs() -> list[str]:
    import json
    cfg = json.loads((PROJECT / "config" / "config.example.json").read_text())
    return cfg["exchange"]["pair_whitelist"]


if __name__ == "__main__":
    # python scripts/paper_gap.py --update-only      just save the latest Kraken candles
    # python scripts/paper_gap.py neuroevo 20261207  backtest one bot from that day
    import sys
    update_kraken_candles(pairs())
    if sys.argv[1:] != ["--update-only"]:
        print(f"{backtest_return(sys.argv[1], sys.argv[2]):+.2%}")
