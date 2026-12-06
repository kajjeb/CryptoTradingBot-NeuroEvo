# CryptoTradingBot-NeuroEvo

A neuroevolution trading sketch that reuses the 9-6-3 ANN and GA approach from the ESP32 projects.

```
candles ──► features.py (9 inputs, scaled to -1..1)
               │
               ▼
        neuro_engine.py  9-6-3 net, tanh, argmax → BUY / HOLD / SELL
               │                       ▲
               ▼                       │ genomes (81 floats)
          fitness.py  long/flat backtest with fees → score
               │
     evolve.py  GA on TRAIN · keeps the champion that scores best on VALIDATE · reports on TEST
               │
               ├─► trader_weights.json ──► NeuroEvoStrategy.py (Freqtrade backtest / dry-run)
               └─► trader_weights.h    ──► ESP32 shared library (optional, e.g. a Cardputer display)
```

## Folder layout
| Path | What it is |
|---|---|
| `user_data/strategies/` | Freqtrade strategy (`NeuroEvoStrategy.py`) plus the files it needs at trading time: `features.py`, `neuro_engine.py`, and the evolved `trader_weights.json` / `.h` |
| `neuroevo/` | Offline tools: `evolve.py` (the GA), `fitness.py` (fast backtest used as the score), `compare_with_freqtrade.py` |
| `config/` | Freqtrade settings. `config.example.json` is the Kraken dry-run setup for 8 coins in USD; `history-binance.json` switches downloads and backtests to Binance's longer history; the other two are overlays for the comparison run |
| `doc/` | Setup guide, glossary, results, and the original hand-down notes |

## Steps
Full instructions for the Steam Deck are in [doc/steam-deck-setup.md](doc/steam-deck-setup.md). In short:
1. `pip install freqtrade` in a venv
2. `freqtrade download-data -c config/config.example.json -c config/history-binance.json -t 1h --timerange 20221201-`
3. `python neuroevo/evolve.py user_data/data/binance/BTC_USDT-1h.feather --generations 80`
4. `freqtrade backtesting -c config/config.example.json -c config/history-binance.json -s NeuroEvoStrategy --fee 0.001 --timerange <test dates>`
5. `freqtrade trade -c config/config.example.json --dry-run` and paper-trade for weeks before using real money

Short names are explained in [doc/glossary.md](doc/glossary.md).

## Things to tune
- **`fitness.score()`**: this function decides what "good" means for your strategy. Try scoring the result against buy-and-hold.
- **Inputs**: add a "currently in position" input. Freqtrade would then need `custom_exit` to use it.
- **Walk-forward**: re-evolve every month on a rolling window. This works like your gateway's tournaments.
- **Population fitness across several coins** (BTC, ETH, SOL) to reduce overfitting to one chart.

The stoploss in the strategy is a hard limit that the net can't override. Keep exchange API keys off the ESP32 boards.
