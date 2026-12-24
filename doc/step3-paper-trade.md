# Step 3: paper trade beside benchmarks

Seven Freqtrade bots run in **dry-run** on a home Linux PC (on the Steam Deck until 2026-12-22): live Kraken prices, fake money
($10,000 each), no orders sent, no API key. Each bot has its own database, log and
web port, so their results never mix. An hourly snapshot records what each bot is worth,
and a full report compares them every Monday at 8:00, with a short summary every morning at 5:20, posted at 5:30 (the PC's local time).

## The bots

| Bot | Strategy file | Port | What it does | Why it is there |
|---|---|---|---|---|
| `neuroevo` | `NeuroEvoStrategy.py` | 8091 | The evolved 9-6-3 network with the current `trader_weights.json`, 8% stoploss | The thing we test. Its live behaviour goes on record even before it is good |
| `buyhold` | `BuyAndHoldStrategy.py` | 8092 | Buys all 9 coins once (1/9 each), never sells | **Buy & hold per coin** (each trade) and the **equal-weight basket** (the whole bot) in one |
| `trend50` | `TrendFollow50Strategy.py` | 8093 | Holds a coin while its daily close is above its 50-day average | The simplest rule with research support. If NeuroEvo can't beat this, evolution adds nothing |
| `breakout` | `BreakoutStrategy.py` | 8094 | Holds a coin after new highs, voted over 10 to 160 day lookbacks, exits on a channel stop | The strongest published long/flat multi-coin rule ("Catching Crypto Trends", 2025); a hard benchmark |
| `sample` | `sample_strategy.py` (Freqtrade's own) | 8095 | Freqtrade's stock example: RSI, Bollinger bands, TEMA | A "stock Freqtrade strategy", run unchanged |
| `neuroevo-slow` | `NeuroEvoSlowStrategy.py` | 8096 | The 15-net vote on the slow inputs (`trader_weights_slow.json`), one decision a day, 8% stoploss then a 1-day lock, **limit orders at 0.4% fee** | The first NeuroEvo version with out-of-sample skill after fees ([step2-round3-results.md](step2-round3-results.md)). Added 2026-12-07 |
| `neuroevo-reentry` | `NeuroEvoSlowReentryStrategy.py` | 8097 | Same as `neuroevo-slow`, but after a coin is sold it is bought again only on a daily close above its previous 20-day high | The only change that held on every data set, across lookbacks 10-50 days, in Freqtrade (test +17.3% vs +13.2%) and against random timing; still not proven skill (deflated Sharpe 13% at 53 trials, [step2-new-data-results.md](step2-new-data-results.md)). Added 2026-12-07 for the long run test |
| *blend* | (computed in the report) | | Half the basket, half NeuroEvo | A bot can be worth running as crash protection even if it doesn't beat buy & hold alone |

All bots except `neuroevo-slow` and `neuroevo-reentry`: Kraken USD prices, 1h candles, market orders, **0.8% fee per buy and per sell**
(Kraken taker fee at Karl's tier), long/flat only, at most one trade per coin.
Benchmarks follow their published rules, so only NeuroEvo has the 8% stoploss.

Freqtrade's sample strategy is GPL-3 licensed; this repo is MIT. So the file is not in Git:
`scripts/paper.sh install` asks Freqtrade to write its own copy into `user_data/strategies/`.

## What must stay on

The bots run **inside the `dev` box, on the home PC**. They need:
- the PC **switched on** (not suspended) and online;
- lingering switched on for your user (`loginctl enable-linger $USER`, once), so the services
  start at boot without anyone logging in;
- nothing else: the PC needs no screen or keyboard, and you can close the SSH session.

**Sleep:** a sleeping or powered-off computer freezes the bots. When it is back, they carry on
from the newest candle; the hours in between are simply missed (in a real account, nothing would
have been bought or sold either).

**Setting it up on a new computer:** `scripts/paper.sh install` can stop if Kraken takes too long
to answer; run it again until it finishes, then `scripts/paper.sh start`. Run the bots on one
computer only, or two copies will publish to the same branch.

Hourly snapshots, the daily summary and the Monday report are systemd timers with "catch up" switched on: if
the PC was off or asleep at that time, they run as soon as it is back.

**Self-healing:** on 2026-12-19 the Deck slept for about 22 hours. After it woke, systemd showed
every bot as "active", but one bot (the sample strategy) had jammed while entering the box
(seven bots entered it at the same instant) and never started. Nothing noticed for two days.
Two guards now exist:
- each bot waits 20 seconds per place in the list before entering the box, so they enter one at a time
  (the service allows 300 seconds to start: with systemd's default of 90, the bots that wait 100 and
  120 seconds were stopped before they could start);
- a health check (`paper-heal.timer`, every 10 minutes, first one 10 minutes after boot) pings
  every bot's web port. A bot that is stopped is started; a bot that has been "active" for over
  10 minutes without answering is restarted. It runs on the computer itself and never enters the box,
  so it can't jam the same way. Its decisions go to the journal:
  `journalctl --user -u paper-heal.service -n 30`.

The summary also marks a bot "NOT ANSWERING since ..." if its last snapshot is over 3 hours old,
so a stuck bot can't hide behind old numbers.

## Commands

From a terminal, inside the `dev` box or not (the script finds its way):

```bash
cd ~/dev/"CryptoTradingBot NeuroEvo"
git pull
scripts/paper.sh install      # once: API password, stock strategy, Kraken candles, services
scripts/paper.sh start        # start all seven bots (they also start at every login from now on)
scripts/paper.sh status       # one line per bot: value now, change, open and closed trades
scripts/paper.sh logs neuroevo   # watch one bot's log; Ctrl+C to leave
scripts/paper.sh report       # write the full comparison report now (also runs Monday 08:00)
scripts/paper.sh summary      # write the short summary now (also runs every day at 05:20, posted to Karl at 05:30)
scripts/paper.sh publish-setup   # once: also push reports and summaries to the paper-reports branch
scripts/paper.sh restart neuroevo   # e.g. after new trader_weights.json
scripts/paper.sh heal         # check every bot now and restart any that is stopped or stuck (also runs every 10 minutes)
scripts/paper.sh stop         # stop all bots (they start again at next login)
scripts/paper.sh uninstall    # stop for good and remove the services; results stay
```

Where things are (all in `user_data/`, not in Git):

| Path | What |
|---|---|
| `paper/<bot>.sqlite` | Each bot's trades (Freqtrade database). Delete one to restart that bot from $10,000 |
| `paper/snapshots.csv`, `paper/coins.csv` | Hourly value of every bot and price of every coin; opens in any spreadsheet |
| `paper/reports/<date>.md`, `summary-<date>.md` | Monday reports and daily summaries |
| `paper/publish/` | Checkout of the `paper-reports` branch, if publishing is set up |
| `paper/api.json` | Random password for the bots' local web API (the report and, later, the Cardputer use it) |
| `logs/paper-<bot>.log` | Each bot's log |
| `data/kraken/` | Kraken candles saved with every report, for the backtest column |

The web ports only listen on the computer the bots run on (127.0.0.1). They start at 8091 because
Steam already uses 8080 and 8081 on the Deck, where the bots first ran (8081 is its remote debugger in Developer Mode). Step 4 (Cardputer) will open
one to the home network.

## Reading the Monday report

| Column | Meaning |
|---|---|
| Value now | What the bot's $10,000 is worth now, in US dollars |
| Since start | Value now / $10,000 - 1, after fees, open trades counted at today's price |
| Last 24 h | Change over the last 24 hours. Mostly noise: crypto moves a few percent a day by itself |
| Last 7 days | Change over the last week |
| Max drawdown | Worst drop from a previous high so far |
| In market (7 d) | Average share of the 9 coin slots holding a coin |
| Trades | Closed round trips since the start |
| Backtest, same dates | Freqtrade's backtest of the same strategy over the same days, on Kraken candles |
| Gap | Paper minus backtest. Small = the backtests can be trusted. Large = they miss something real |

The gap matters because a 2026 study of 32 methods found paper trading predicts live results
much better than backtests (see the research report). The buy & hold basket starts about
0.8% down: that is the fee for buying the coins.

A few weeks is far too short to prove skill. One good week is mostly luck. Look for bots that
are broken (not trading, errors in the log) and for gaps that keep growing.

## The daily summary

One line per bot: what its $10,000 is worth now (and the change since the start), change over the last 24 hours, and how many of the
9 coins it holds now. No backtests, so it runs in seconds. If the newest snapshot is more than
3 hours old it says so: the computer was probably off or asleep, or a bot is down.

## Reading it away from home

`scripts/paper.sh publish-setup` (once) makes every report and summary also go to the
`paper-reports` branch on GitHub: `latest-summary.md` and `latest-report.md` are the newest,
`reports/` keeps them all. The branch holds only
reports, never code, and they contain only fake-money results. The repo is public, so anyone
could read them. Claude reads `latest-summary.md` each morning and posts it in the project.
If the PC is offline, the push waits for the next report.

## Known limits

- The breakout benchmark is simplified: the paper sizes positions by volatility and by how
  many lookbacks agree; ours is fully in or out. Lookbacks stop at 160 days.
- The basket is bought once and never rebalanced.
- Freqtrade backtests of the buy & hold bot sometimes show 8 trades instead of 9: at the
  forced sale on the last candle, Freqtrade can drop one trade from its results (seen with
  LINK on Binance data ending 2026-12-06; ending on 2026-06-01 all 9 show). The paper bot
  itself holds all 9. If the report's backtest column for buy & hold looks off, this is why.
- Five bots ask Kraken for prices; if the logs show "rate limit" warnings, Freqtrade retries
  by itself. Tell Claude if they keep appearing.
- Monthly re-evolution is run by hand; see "Monthly re-evolution" below.

## Monthly re-evolution

Run this in a separate copy of the repository (a Git worktree), never in the folder the bots run
from, and check free memory first. It needs candle data that reaches today.

1. **Check for peeking at the future.** Scrambles later prices and confirms that earlier inputs,
   signals and trades don't move.
   `python neuroevo/lookahead_check.py user_data/data/binance`
2. **Evolve a candidate on data that stops at least 30 days ago** (for 2027-01-07: stop at
   2026-12-07). Each candidate's daily results are saved in `results/daily/`: commit that file.
   `python neuroevo/evolve.py user_data/data/binance --inputs slow --candle-hours 24 --cooldown-hours 24 --fee 0 --seeds 15 --end 2026-12-07 --out user_data/candidate_slow.json`
3. **Compare it with the weights the bots use, on the days after both were frozen.**
   `python neuroevo/champion_gate.py user_data/data/binance --candidate user_data/candidate_slow.json --champion-frozen 2026-12-07`
   It says SWAP only if the candidate earned more and its timing was better in at least 80% of
   re-drawn histories. Each look is logged in `doc/holdout-looks.md`: commit that too.
4. **If it says SWAP**, copy the candidate over `user_data/strategies/trader_weights_slow.json`
   in a pull request. After that, the new `data_end` in the file replaces `--champion-frozen`.

30 days is a short test. A KEEP is the likely answer, above all while the market falls and both
sets sit in cash.
