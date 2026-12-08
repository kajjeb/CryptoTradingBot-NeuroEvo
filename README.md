# CryptoTradingBot-NeuroEvo

A neuroevolution trading sketch that reuses the 9-6-3 ANN and GA approach from the ESP32 projects.

```
candles ──► features.py (9 inputs, scaled to -1..1)
               │
               ▼
        neuro_engine.py  9-6-3 net, tanh, argmax → BUY / HOLD / SELL
               │                       ▲
               ▼                       │ genomes (81 floats)
          fitness.py  long/flat backtest, fees + 8% stoploss → timing skill vs buy & hold
               │
     evolve.py  GA on TRAIN (all coins) · keeps the champion that scores best on VALIDATE · reports on TEST
               │
               ├─► trader_weights.json ──► NeuroEvoStrategy.py (Freqtrade backtest / dry-run)
               └─► trader_weights.h    ──► ESP32 shared library (optional, e.g. a Cardputer display)
```

## Folder layout
| Path | What it is |
|---|---|
| `user_data/strategies/` | Freqtrade strategies: benchmarks (`BuyAndHold`, `TrendFollow50`, `Breakout`) and `NeuroEvoStrategy.py` plus the files it needs at trading time: `features.py` (fast inputs), `features_slow.py` (slow inputs), `neuro_engine.py`, and the evolved `trader_weights.json` / `.h` (`trader_weights_slow.*` = the 15-net slow vote) |
| `scripts/` | Paper trade: `paper.sh` (install/start/stop/status/report), hourly snapshot, daily summary, Monday report, `systemd/` service files |
| `neuroevo/` | Offline tools: `evolve.py` (the GA), `fitness.py` (fast backtest and the score), `market_data.py` (loads coins, splits dates), `report.py` (results per coin, basket, crash, rally), `compare_with_freqtrade.py` |
| `config/` | Freqtrade settings. `config.example.json` is the Kraken dry-run setup for 9 coins in USD; `history-binance.json` switches downloads and backtests to Binance's longer history; the other two are overlays for the comparison run; `paper/` holds the paper-trade settings, one file per bot |
| `doc/` | Setup guide, glossary, results, and the original hand-down notes |

## Roadmap (step-by-step checklist)
This list is the project's to-do list. Every pull request ticks off what it finished and
adds what it learned, so this section always shows where the project stands.

**Step 1: setup and data** ✅ done (PR #1)
- [x] Code in the repo, Freqtrade installed on the Steam Deck (`dev` box), see [doc/steam-deck-setup.md](doc/steam-deck-setup.md)
- [x] ~4 years of 1h candles for 9 coins (Binance history; trading will be on Kraken)
- [x] Freqtrade's backtest agrees with `fitness.py` ([doc/step1-results.md](doc/step1-results.md))

**Step 2: make it trade** (in progress)
- [x] Explain the old score and why it rewarded sitting in cash
- [x] New score: timing skill against buy & hold, so "always in cash" and "always holding" both score 0
- [x] Evolve one net on all 9 coins at once, scored on 90-day pieces of every coin
- [x] Kraken's real fee (0.80% taker / 0.40% maker per side) and the 8% stoploss inside the backtest
- [x] Out-of-sample report: each coin, the 9-coin basket, cash, worst crash and best rally ([doc/step2-results.md](doc/step2-results.md))
- [x] Check the new stoploss model against Freqtrade on the Deck: they agree (trades, stops and entry times identical; returns within 0.2 points)
- [x] Result: no net beats buy & hold out-of-sample yet; with real fees the GA learns to (almost) never trade
- [x] Round 2: 4h / 12h / daily decisions, cooldown after a stoploss, maker fee, "worst third" score, 5 seeds + vote ([doc/step2-round2-results.md](doc/step2-round2-results.md))
- [x] Result: still no skill after fees. Fee breakeven of the inputs' signal is below 0.05% per side; Kraken's cheapest is 0.40%
- [x] Round 3: 9 slow inputs (week/month momentum, 50/200-day averages, 90-day drawdown, BTC trend), daily decisions ([doc/step2-round3-results.md](doc/step2-round3-results.md))
- [x] Result: first out-of-sample skill after the 0.40% maker fee (15/15 seeds positive in validation, 14/15 in test; vote: +12% vs −37% buy & hold in test). One bear-market test period only
- [x] Freqtrade strategy for the slow daily vote (`NeuroEvoSlowStrategy.py`): matches fitness.py trade for trade; Freqtrade 9-coin backtest +13.2% vs market −35.5% (test), −12.5% vs −33.4% (validate)
- [x] Walk-forward: re-evolve the slow vote every 4 months from 2024-04 (8 test pieces, incl. two rallies), next to three simple trend rules ([doc/step2-walk-forward-results.md](doc/step2-walk-forward-results.md))
- [x] Result: +25.7% vs buy & hold −39.2% over 2024-04 → 2026-12, beat buy & hold in 7 of 8 pieces; but the 50-day-average rule is close (+16.1%) and, allowing for ~40 configurations tried, the evidence is still weak (deflated Sharpe 6%)
- [x] Stake rules on the same nets: volatility-targeted stake helps (+40.0%, Sharpe 0.60, drawdown 37% vs 43%), and a 7-day minimum hold on top helps again (+45.7%, Sharpe 0.66, drawdown 35%); stake-by-agreement and exit-on-volatility-spike don't. Trial count kept in [doc/trial-log.md](doc/trial-log.md)
- [x] Random-timing and market-regime checks (`neuroevo/skill_checks.py`): most of the gain comes from being in cash a lot, not from timing (same trades on random dates: +29.9%, real +52.0%, real beats 84%); real timing shows in rallies, and sideways markets cost money
- [x] `NeuroEvoSlowVolStrategy.py`: the slow vote with the volatility-targeted stake and the 7-day minimum hold; not a paper bot
- [x] Freqtrade check of `NeuroEvoSlowVolStrategy` on the Deck: test +14.3% (plain vote +13.2%), validate −2.7% (plain −12.5%); 7-day hold works as designed
- [x] Downloaded older history (2017 → 2022), 8 unseen coins and dead coins (LUNA, FTT) with `neuroevo/binance_archive.py`, and tested the frozen procedure on them ([doc/step2-new-data-results.md](doc/step2-new-data-results.md))
- [x] Result: the plain vote is a real crash filter on unseen data (out of LUNA and FTT before most of their collapse; +17% on unseen coins in 2024-26 while they halved), but lags buy & hold and the 50-day rule in the 2019-22 bull years; the volatility stake and 7-day hold only help in falling markets; the efficiency-ratio gate (trial 46) fails
- [x] 50/50 blend of the vote and the 50-day rule: lands between the two, not better than both (research idea 39)
- [x] Mixed vote of different voters (15-net vote + 50-day rule + breakout rule, equal or weighted): best of all in the 2019-22 bull (+963.9%) but worse than the plain vote in 2024-26 and on unseen coins' worst pieces; fails its pre-registered bar (trials 47-48)
- [x] Re-buy a coin only on a new 20-day high (trial 50): passes on all five data sets (fewer trades, lower drawdown everywhere, e.g. 2024-26 +56.0% vs +25.7%); regime switch and a 4th slower net voter fail (trials 49, 51)
- [x] Check `NeuroEvoSlowReentryStrategy` in Freqtrade on the Deck (test +17.3% vs +13.2%, validate -1.2% vs -12.5%)
- [x] Seventh bot `neuroevo-reentry` added (port 8097, same orders and fee as `neuroevo-slow`; Karl's go 2026-12-07)
- [x] Start `neuroevo-reentry` on the Deck (started 2026-12-07)
- [x] Random timing of the re-entry rule on unseen coins (`neuroevo/random_timing_new_data.py`): beats 53% and 79% of random timings, so the gain is mostly fewer trades, not proven timing
- [x] Same-exposure check (trial 54): the plain vote at the re-entry rule's time in market has a smaller worst piece on all 5 sets and a higher return on 3, so the rule is mostly a smaller stake

**Step 3: paper trade** (weeks, on the Deck), in progress: see [doc/step3-paper-trade.md](doc/step3-paper-trade.md)
- [x] Five dry-run bots on Kraken prices, each with its own database and port: NeuroEvo (current weights), buy & hold (per coin + equal-weight basket), 50-day trend follower, breakout vote, Freqtrade's stock sample strategy (PR #3)
- [x] Bots restart on their own after a reboot (systemd user services); hourly snapshots (PR #3)
- [x] Weekly comparison report, with the 50/50 basket + NeuroEvo blend and the backtest-vs-paper gap (PR #3)
- [x] Short summary every morning at 05:30 (full report stays on Mondays), last-24-hours column, optional push to the `paper-reports` branch (PR #12)
- [x] Summary and Monday report show each bot's dollar value (PR #13)
- [x] Tested on the Deck and started: first paper day 2026-12-07 (UTC). Fixes from the test: web ports 8091-8095 (Steam holds 8080/8081), no CoinGecko currency conversion (rate limit hung the bots' API), backtests of the paper configs work again (PR #3)
- [ ] NeuroEvo protections (stoploss cooldown, daily loss limit): with the step 2 rework, in `NeuroEvoStrategy.py`
- [ ] Swap in better NeuroEvo weights when step 2 finds them (restart the `neuroevo` bot)
- [x] Sixth bot `neuroevo-slow` added (port 8096, limit orders, 0.40% fee)
- [x] Start `neuroevo-slow` on the Deck after merge (started 2026-12-07)
- [ ] Monthly walk-forward re-evolution
- [ ] Review the paper trade before any real money

**Step 4: ESP32 companion** (Cardputer)
- [ ] Status display from Freqtrade's API
- [ ] Alerts
- [ ] Physical kill switch

## Commands
Full instructions for the Steam Deck are in [doc/steam-deck-setup.md](doc/steam-deck-setup.md). In short:
1. `pip install freqtrade` in a venv (optional, for a faster evolution: `pip install numba`)
2. `freqtrade download-data -c config/config.example.json -c config/history-binance.json -t 1h --timerange 20221201-`
3. `python neuroevo/evolve.py user_data/data/binance` evolves one net on all coins and prints the report (best so far: `--inputs slow --candle-hours 24 --cooldown-hours 24 --fee 0 --seeds 15`)
4. `python neuroevo/report.py user_data/data/binance` re-prints the report for the saved weights
5. `freqtrade backtesting -c config/config.example.json -c config/history-binance.json -s NeuroEvoStrategy --fee 0.008 --timerange <test dates>`
6. `scripts/paper.sh install` then `scripts/paper.sh start`: paper-trade all bots for weeks before using real money ([doc/step3-paper-trade.md](doc/step3-paper-trade.md))

Short names are explained in [doc/glossary.md](doc/glossary.md).

## Things to tune
- **`fitness.score()`**: this function decides what "good" means for your strategy. It now scores timing skill against buy & hold on every coin.
- **Inputs**: add a "currently in position" input. Freqtrade would then need `custom_exit` to use it.
- **Walk-forward**: re-evolve every month on a rolling window. This works like your gateway's tournaments.

The stoploss in the strategy is a hard limit that the net can't override. Keep exchange API keys off the ESP32 boards.

## Working with Claude
Start a message with a tag that says where you are, so Claude knows what you can do right now:

| Tag | Where | What Claude does |
|---|---|---|
| `[Deck]` | At the Steam Deck | May suggest hands-on steps: pulling, running commands, plugging in the Cardputer |
| `[Phone]` | Android phone | Short answers; anything that needs a keyboard waits |
| `[Work]` | claude.ai at work | No Deck access, so Deck tasks wait; review, read and decide only |

No tag means the same place as last time.
