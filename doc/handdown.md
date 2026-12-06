# Handdown: Neuroevolution Crypto Trading Bot

## Purpose
Build a crypto trading bot that reuses the neuroevolution techniques from my ESP32 projects: the Tic-Tac-Toe ANN on the M5Stack Cardputer and the 9-6-3 Bobiverse probe ANN.

## Related projects
- **Shared ESP32 engine library** (PlatformIO, VS Code): the C++ ANN and GA. The trader's Python engine mirrors its flat genome layout, so weights can be exported as a `.h` file.
- **Project 1:** Tic-Tac-Toe over ESP-NOW. The gateway runs tournaments and the nodes train between them. This is the model for walk-forward retraining here.
- **Project 2:** Bobiverse probes with a 9-6-3 ANN. The trader uses the same topology.
- **Project 3:** Offline NDT radiograph ANN. It's on a separate track and isn't related to this project.

## Decisions so far
- **Approach:** an open-source framework, **Freqtrade** (Python, free, has backtesting, dry-run mode and Telegram/web control), plus my own neuroevolution model. No paid hosted bot.
- **Network:** 9-6-3 with tanh hidden layer. The outputs are picked by argmax: BUY / HOLD / SELL.
- **Trading mode:** long/flat only (no shorting). A signal at candle t is executed at candle t+1, with a 0.1% fee per side.
- **Where evolution runs:** on a PC, not the ESP32, because it needs years of candles and thousands of backtests.
- **Role of the ESP32:** optional accessories only, such as a Cardputer dashboard, alerts or a physical kill switch. **Exchange API keys never go on the boards.**
- **Validation:** price history is split 60% train / 20% validate / 20% test. The GA evolves on train, the champion with the best validation score is kept, and the test split is only used for the final report.
- **Hard stoploss:** 8%, set in the Freqtrade strategy. The network can't override it.

## Files (upload these with this document)
| File | Role |
|---|---|
| `neuro_engine.py` | `Net` (any topology, vectorised forward pass); `evolve()` GA with elitism 4, tournament k=3, uniform crossover 0.7, Gaussian mutation (rate 0.08, sigma 0.25), weight clip ±4, `on_generation` callback; save/load JSON; `export_c_header()` |
| `features.py` | `compute_features(df)` produces 9 inputs scaled by volatility and squashed with tanh: ret_1, ret_4, ret_24, rsi_14, dist_ema20, dist_ema50, ema20_slope, volatility_24, volume_z. **Used by both the evolver and the live strategy.** |
| `fitness.py` | Vectorised long/flat `backtest()` that returns total return, buy&hold, max drawdown, Sharpe-like ratio, trade count and time in market. `score()` = Sharpe − 2×maxDD − 0.002×trades, or −1 if fewer than 10 trades |
| `evolve.py` | Command-line tool: `python evolve.py data.csv/.feather` or `--synthetic`. Writes `trader_weights.json` and `trader_weights.h` |
| `NeuroEvoStrategy.py` | Freqtrade `IStrategy` (v3, 1h timeframe, 250 startup candles). Loads the JSON weights and maps BUY→enter_long, SELL→exit_long |
| `README.md` | Pipeline diagram and run steps |

## Status
- The code runs. A synthetic-data smoke test took about 2 seconds for 40 generations of 60 genomes (81 weights each).
- **Finding:** on synthetic data the chosen network mostly stayed out of the market. It returned −2.5% on the test split while buy&hold returned +18%. **The scoring function needs work.** Right now it rewards avoiding risk more than beating the market.
- The strategy was only tested against a stand-in for Freqtrade, because Freqtrade wasn't installed. **It hasn't been run in real Freqtrade yet.**

## Next steps
1. Install Freqtrade and download BTC/USDT 1h data from 2022 onward. Run `evolve.py` on real data.
2. Run `freqtrade backtesting -s NeuroEvoStrategy` and check that it agrees with `fitness.py`.
3. Rework `score()`, for example to score against buy&hold or to require a minimum time in the market.
4. Evolve across several coins (BTC, ETH, SOL) to reduce overfitting.
5. Add monthly walk-forward re-evolution on a rolling window, like the project 1 tournaments.
6. Optionally add a "currently in position" input. This needs Freqtrade's `custom_exit`.
7. Paper-trade with `--dry-run` for several weeks before using any real money.
8. Optional: a Cardputer status display that uses `trader_weights.h` or receives alerts.

## Cautions
- Overfitting is the main risk. Neuroevolution is very good at memorising past price data.
- Only trade money I can afford to lose. Most retail bots don't beat the market after fees.
