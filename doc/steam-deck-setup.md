# Steam Deck setup (Freqtrade inside the `dev` Distrobox)

Everything runs inside the Ubuntu 24.04 Distrobox box called `dev`, so SteamOS
itself stays untouched (SteamOS updates wipe changes to the system, but your
home folder and the box survive).

**Paper bots:** since 2026-12-22 the seven dry-run bots run on a home Linux PC, not on the Deck.
Don't run `scripts/paper.sh install` on the Deck while the PC is running them, or two copies will
publish to the same branch. The steps below are still how the Deck itself was set up.

Project folder used below: `~/dev/CryptoTradingBot NeuroEvo`
(the space in the name means the path must be in quotes).

## 1. Enter the box and install the build tools (once)

```bash
distrobox enter dev
sudo apt update
sudo apt install -y python3-venv python3-dev build-essential git
```

## 2. Get the code (once)

```bash
cd ~/dev/"CryptoTradingBot NeuroEvo"
git clone https://github.com/kajjeb/CryptoTradingBot-NeuroEvo.git .
```

To try a branch that is not merged yet, add `-b <branch-name>` after `clone`.

The `.` at the end clones into the current folder instead of making a sub-folder.
(It only works while the folder is empty.)

## 3. Make a private Python environment and install Freqtrade (once)

A venv (virtual environment) is a folder with its own copy of Python libraries,
so Freqtrade's many libraries don't clash with anything else on the Deck.

```bash
python3 -m venv .venv
source .venv/bin/activate          # do this every time you open a new terminal
pip install -U pip wheel
pip install freqtrade              # takes a few minutes; pulls numpy, pandas, ccxt, ...
freqtrade --version
```

Your prompt shows `(.venv)` while the environment is active. `deactivate` leaves it.

## 4. Download the historical candles

About 4 years of 1-hour candles for 9 coins (BTC, ETH, SOL, BNB, XRP, ADA, AVAX, LINK, HBAR):

```bash
freqtrade download-data -c config/config.example.json -c config/history-binance.json -t 1h --timerange 20221201-
```

**Why two exchanges?** Paper trading (and later real trading) uses **Kraken**, priced in US
dollars, because Kraken works in Quebec (`config/config.example.json`). But Kraken's API only
returns the last 720 candles (30 days of 1h), so Freqtrade would have to rebuild 4 years from
every single trade, which takes many hours. Binance serves 4+ years of candles in minutes and
works for public price data, so the overlay `config/history-binance.json` switches downloads and
backtests to Binance (priced in USDT). These big coins trade at almost the same price on every
large exchange, so the history is a fair stand-in. Kraken also offers its own history as
downloadable files, if we ever want to check the difference.

The files land in `user_data/data/binance/` as `.feather` files (a few MB each).
They are **not** stored in Git (see `.gitignore`): anyone can re-download them with
the line above. Running the same line later only adds the new candles.

No API key is needed for downloading or backtesting: prices are public.
**Never put exchange API keys in a file that goes to GitHub.** Keep them in
`config/config.json` (ignored by Git) or in environment variables, and never on the ESP32 boards.

## 5. Evolve a network on real data

```bash
pip install numba        # optional: makes the backtest loop ~100x faster (BSD license)
python neuroevo/evolve.py user_data/data/binance
```

It evolves one network on all coins in the folder, prints the dates of the train / validate /
test splits and a report (each coin, the basket, a crash and a rally), and writes
`user_data/candidate.json` (for Freqtrade) and `candidate.h` (for the ESP32).

The weights in use, `user_data/strategies/trader_weights.json`, stay as they are. To print a
candidate's report again, add `--weights user_data/candidate.json` to `neuroevo/report.py`.

## 6. Check the result with Freqtrade's own backtester

Freqtrade's strategy reads `user_data/strategies/trader_weights.json`. To check a new candidate,
copy it there first, in a separate copy of the repository (a Git worktree), never in the folder
the paper bots run from:

```bash
cp user_data/candidate.json user_data/strategies/trader_weights.json
```

Normal run (all 9 coins, 8% stoploss active):

```bash
freqtrade backtesting -c config/config.example.json -c config/history-binance.json -s NeuroEvoStrategy --fee 0.008 \
    --timerange <test dates printed by evolve.py>
```

Comparison run (one coin, all the money in each trade like `fitness.py`, then the side-by-side table):

```bash
freqtrade backtesting -c config/config.example.json -c config/history-binance.json -c config/compare-single-pair.json \
    -s NeuroEvoStrategy --fee 0.008 -p BTC/USDT --timerange <test dates>
python neuroevo/compare_with_freqtrade.py --pair BTC/USDT --timerange <test dates>
```

To compare without the stoploss, add `-c config/no-stoploss.json` to Freqtrade and `--stoploss 0`
to the compare script.

## 7. Paper trading (later, step 3 of the plan)

```bash
freqtrade trade -c config/config.example.json --dry-run
```

This one uses Kraken's live prices (no overlay). Not yet: step 2 found no network worth
paper trading (see [step2-results.md](step2-results.md)).
