# Steam Deck setup (Freqtrade inside the `dev` Distrobox)

Everything runs inside the Ubuntu 24.04 Distrobox box called `dev`, so SteamOS
itself stays untouched (SteamOS updates wipe changes to the system, but your
home folder and the box survive).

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

About 4 years of 1-hour candles for the 8 coins listed in `config/config.example.json`
(BTC, ETH, SOL, BNB, XRP, ADA, AVAX, LINK, all priced in USDT):

```bash
freqtrade download-data -c config/config.example.json -t 1h --timerange 20221201-
```

The files land in `user_data/data/binance/` as `.feather` files (a few MB each).
They are **not** stored in Git (see `.gitignore`): anyone can re-download them with
the line above. Running the same line later only adds the new candles.

If Binance refuses the connection from your location, use another exchange with long
history, for example OKX: add `--exchange okx` to the command, and use
`user_data/data/okx/...` in the paths below.

No API key is needed for downloading or backtesting: prices are public.
**Never put exchange API keys in a file that goes to GitHub.** Keep them in
`config/config.json` (ignored by Git) or in environment variables, and never on the ESP32 boards.

## 5. Evolve a network on real data

```bash
python neuroevo/evolve.py user_data/data/binance/BTC_USDT-1h.feather --generations 80
```

It prints the dates of the train / validate / test splits and writes
`user_data/strategies/trader_weights.json` (for Freqtrade) and `trader_weights.h` (for the ESP32).

## 6. Check the result with Freqtrade's own backtester

Normal run (all 8 coins, 8% stoploss active):

```bash
freqtrade backtesting -c config/config.example.json -s NeuroEvoStrategy --fee 0.001 \
    --timerange <test dates printed by evolve.py>
```

Comparison run (one coin, same rules as `fitness.py`, then the side-by-side table):

```bash
freqtrade backtesting -c config/config.example.json -c config/compare-single-pair.json \
    -c config/no-stoploss.json -s NeuroEvoStrategy --fee 0.001 \
    -p BTC/USDT --timerange <test dates>
python neuroevo/compare_with_freqtrade.py --pair BTC/USDT --timerange <test dates>
```

## 7. Paper trading (later, step 3 of the plan)

```bash
freqtrade trade -c config/config.example.json --dry-run
```

Not yet: the scoring function gets reworked first (step 2).
