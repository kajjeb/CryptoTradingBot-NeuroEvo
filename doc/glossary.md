# Glossary

Short names and jargon used in this project, in alphabetical order.
Each code file also explains its own abbreviations at the top.

| Term | Meaning |
|---|---|
| **4h candle** | One candle covering 4 hours, made by merging four 1h candles (`--candle-hours 4`). |
| **alpha (timing skill)** | Strategy log return minus (time in market × buy & hold log return), per year. Always in cash = 0, always holding = 0, random trading < 0. Positive only if the net is in the coin during the better hours. The GA's score (`fitness.score`). |
| **ANN** | Artificial Neural Network. Here a small 9-6-3 network: 9 inputs, 6 hidden neurons, 3 outputs. |
| **API (web API, REST API)** | Application Programming Interface. Here: web addresses on each bot (e.g. `http://127.0.0.1:8091/api/v1/profit`) that answer with numbers in JSON. The report and later the Cardputer read the bots this way. |
| **argmax** | "Index of the biggest value". The output neuron with the highest value wins: 0 = BUY, 1 = HOLD, 2 = SELL. |
| **backtest** | Replay old candles and pretend to trade them, to see how a strategy would have done. |
| **basket (equal-weight)** | 1/9 of the money in each of the 9 coins. "Buy & hold basket" buys them all at the start and never sells; it is the market benchmark. |
| **benchmark** | A simple strategy to compare against. If our bot can't beat it, the bot isn't adding anything. |
| **blend (50/50)** | Half the money in the buy & hold basket, half in NeuroEvo. Computed in the weekly report, not a separate bot. |
| **breakout** | Buying when the price closes at a new high over the last N days. Our benchmark votes over several N (10 to 160 days). |
| **buy & hold** | Buy at the start, never sell. The simplest benchmark: a strategy that can't beat it is not worth running. |
| **candle** | One time slot of price data (here 1 hour): Open, High, Low, Close prices and Volume. |
| **CCXT** | CryptoCurrency eXchange Trading library. Freqtrade uses it to talk to exchanges. |
| **channel (Donchian)** | Band between the highest high and lowest low of the last N days. The breakout benchmark exits when the price falls below its middle. |
| **cooldown** | A pause after a stoploss exit during which the bot may not buy that coin again (`--cooldown-hours`). Freqtrade's version is the StoplossGuard protection. |
| **data snooping** | Fooling yourself by looking at the same test data many times while trying ideas: sooner or later one looks good by luck. |
| **data.binance.vision** | Binance's public archive of old candles as monthly zip files, including coins Binance no longer lists. Read by `neuroevo/binance_archive.py`. |
| **deflated Sharpe ratio (DSR)** | The chance that a strategy's real Sharpe ratio is above 0, after allowing for how many configurations were tried before it (Bailey & López de Prado, 2014). Try 40 ideas and one will look good by luck; the DSR raises the bar to account for that. |
| **distrobox** | Tool that runs another Linux (here Ubuntu 24.04) inside SteamOS, so normal `apt`/`pip` installs don't touch the read-only system. |
| **down-capture / up-capture** | Up-capture: the share of the market's gain a strategy kept when the market rose. Down-capture: the share of the market's loss it took when it fell. A good timer has high up-capture and low down-capture; one that only sits in cash has both near 0. |
| **drawdown (DD)** | Drop from the highest point reached so far. Max drawdown = the worst one. |
| **dry-run** | Freqtrade paper trading: live prices, fake money, no real orders. |
| **efficiency ratio (Kaufman)** | How straight a price path is over N days: the net move divided by the sum of all the daily moves. 1 = a straight line, near 0 = choppy and back where it started. Says nothing about direction. Pre-registered as an entry gate (doc/trial-log.md, trial 46). |
| **elitism** | The best N genomes go to the next generation unchanged, so the best result is never lost. |
| **EMA** | Exponential Moving Average. An average where recent candles count more. `ema20` ≈ last 20 candles. |
| **equity** | What a bot would hold in dollars if it sold everything now: starting money + closed profits + open profits at today's price. |
| **exchange** | The website that actually buys and sells coins (Binance, Kraken, ...). |
| **expanding window** | A walk-forward where each new training period starts at the beginning of the data and grows, instead of sliding forward. |
| **feather** | Fast binary file format for tables. Freqtrade stores candles in `.feather` files. |
| **feature** | One input number for the network, computed from the candles (see `features.py`). |
| **fee breakeven** | The highest fee per side at which a strategy still has positive timing skill. Ours is below 0.05%; Kraken charges 0.40 to 0.80%. |
| **fee per side** | Cost of each buy or each sell, as a fraction (0.001 = 0.1%). A round trip pays it twice. |
| **fitness** | The single score the genetic algorithm tries to maximise (`fitness.score()`). |
| **Freqtrade (FT)** | Free, open-source Python trading bot. Gives us backtesting, dry-run and live trading. |
| **GA** | Genetic Algorithm: keep the best, breed (crossover), mutate, repeat. |
| **gap (backtest vs paper)** | Paper-trade result minus a backtest over the same dates. Shows how much the backtest misses. |
| **genome** | The flat list of all 81 weights and biases of one network. Same layout as the ESP32 C++ library. |
| **HBAR** | The coin of the Hedera network. |
| **health check / watchdog** | A small job that runs on a timer and checks that something still works, and fixes it if not. Here: `paper.sh heal`, every 10 minutes. |
| **informative pair** | Freqtrade's way to let a strategy read another coin's candles, e.g. BTC's trend while trading SOL. |
| **informative timeframe** | A second candle size a Freqtrade strategy also reads (here 1-day candles beside the 1h ones). |
| **IStrategy** | Freqtrade's base class for strategies ("I" = interface). |
| **log return** | `log(price_now / price_before)`. Adds up nicely over time; ≈ percent change for small moves. |
| **long / flat** | Long = holding the coin. Flat = holding cash. We never short (bet on price going down). |
| **maker / taker fee** | Exchange fees. A taker order fills at once against waiting orders (Kraken, lowest tier: 0.80%). A maker order waits in the order book until someone fills it (0.40%). Paid on every buy and every sell. |
| **minimum hold** | Stay in a coin at least N days after buying, and out at least N days after a SELL signal (the stoploss still fires). Cuts in-and-out flips that only pay fees. `fitness.backtest(min_hold_hours=...)`, `NeuroEvoSlowVolStrategy` (7 days). |
| **numba / JIT** | numba is a Python library (BSD license) that compiles a Python function to machine code the first time it runs (JIT = Just-In-Time). Makes the backtest loop about 100× faster. Optional. |
| **OHLCV** | Open, High, Low, Close, Volume: the five numbers in a candle. |
| **out-of-sample (OOS)** | Data the GA did not train on (here: validate and test). Only out-of-sample results count as evidence. |
| **overfitting** | The model memorises the past instead of learning something that still works later. |
| **pair** | What is traded against what, e.g. `BTC/USDT` = Bitcoin priced in USDT. |
| **paper trade** | Trading with fake money on live prices, to see how a strategy behaves for real without risk. Freqtrade calls it dry-run. |
| **piece** | The score cuts every coin's history into 90-day pieces and wants the net to do well in all of them, not just on average. |
| **ping (web address)** | Freqtrade's built-in "are you alive" address, `/api/v1/ping`, answered without a password. The health check uses it to tell a working bot from a stuck one. |
| **pip** | Python's package installer. |
| **port** | Number that tells apart several web services on one computer. Each paper bot has its own (8091 to 8095; 8080 and 8081 are taken by Steam on the Deck). |
| **ROI** | Return On Investment. Freqtrade's `minimal_roi` is a take-profit table; ours is switched off. |
| **round trip** | One buy plus its sell. Freqtrade counts trades this way. |
| **RSI** | Relative Strength Index, 0 to 100. Above 70 often called overbought, below 30 oversold. |
| **seed** | The starting number of the random number generator. Different seeds give different evolutions; if they disagree a lot, the result is luck. |
| **Sharpe ratio** | Average return divided by how much it wobbles. Higher = smoother gains. `sharpe_like` is our version. |
| **slippage** | The difference between the price a bot expects and the price it really gets, usually 0.05 to 0.3% per trade. |
| **slow inputs** | The 9 inputs in `features_slow.py`: they look back days to months (`--inputs slow`), against hours for the fast inputs in `features.py`. |
| **SMA** | Simple Moving Average: the plain average of the last N closes. `SMA50` on daily candles = 50-day average. |
| **spot** | Buying the real coin (no borrowing, no futures). |
| **stake** | The amount of money put into one trade. `"unlimited"` = split the wallet between open trades. |
| **stoploss** | Automatic sell when a trade is down a set amount. Ours is 8% and the network can't override it. |
| **StoplossGuard** | A Freqtrade protection that locks a coin for a while after a stoploss. |
| **systemd / service / timer** | Linux's service manager. A service is a program it keeps running (and restarts after a crash); a timer runs something on a schedule. `--user` ones belong to the deck user and start at login. |
| **tanh** | Hyperbolic tangent. Squashes any number smoothly into -1..+1. Used in the hidden layer and on the features. |
| **TEMA** | Triple Exponential Moving Average, a faster-reacting average used by Freqtrade's sample strategy. |
| **timerange** | Freqtrade date filter, `YYYYMMDD-YYYYMMDD`. An empty side means "from the start" / "until now". |
| **train / validate / test** | 60/20/20 split of history. Evolve on train, pick the champion on validate, look at test once at the end. |
| **trend following** | Holding a coin while it is going up and stepping aside when it turns down, e.g. while the price is above its 50-day average. |
| **trial (configuration tried)** | One variant whose results we looked at. Counted in doc/trial-log.md, because the more variants tried, the more likely one looks good by luck. |
| **USDT** | Tether, a "stablecoin" meant to stay at 1 US dollar. Most exchange pairs are priced in it. |
| **venv** | Python virtual environment: a private folder of Python libraries for one project. |
| **volatility sizing (volatility-targeted stake)** | Putting less money in a trade when the coin moves wildly, so every trade carries about the same risk. Tested in `neuroevo/stake_variants.py` (`voltarget`); not in a Freqtrade strategy yet. |
| **volatility** | How much the price wobbles; here the standard deviation of hourly log returns over 24 hours. |
| **vote (ensemble)** | Several nets decide together: BUY or SELL only when more than half agree, otherwise HOLD (`neuro_engine.vote`). |
| **walk-forward** | Re-train regularly on the history known up to a date, then trade the next period; repeat, moving forward. `neuroevo/walk_forward.py` does this every 4 months from 2024-04. |
| **weight perturbation** | Add small random noise to every weight and re-test. If the result collapses, the net was balanced on a knife edge (overfit). |
| **worktree (Git)** | A second checkout of the same repository in another folder, on another branch. The paper reports branch lives in `user_data/paper/publish` this way, so the main folder stays on `main`. |
| **z-score** | How many standard deviations a value is away from its recent average. |
| **block bootstrap** | Re-drawing a list of daily results many times in blocks of neighbouring days, to see how often a difference holds up. Used by `neuroevo/champion_gate.py`. |
| **champion / candidate** | Champion: the weights the bots trade now. Candidate: newly evolved weights that must beat the champion on unseen days before they replace it. |
| **lookahead (leakage)** | A calculation that uses a price from the future, which makes backtests look better than real trading. Tested by `neuroevo/lookahead_check.py`. |
| **PBO** | Probability of Backtest Overfitting: how often the best of many candidates on one set of days is below average on another. Needs every candidate's daily results (`results/daily/`); not calculated yet. |
