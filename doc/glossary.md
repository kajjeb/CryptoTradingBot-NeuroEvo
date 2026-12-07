# Glossary

Short names and jargon used in this project, in alphabetical order.
Each code file also explains its own abbreviations at the top.

| Term | Meaning |
|---|---|
| **4h candle** | One candle covering 4 hours, made by merging four 1h candles (`--candle-hours 4`). |
| **alpha (timing skill)** | Strategy log return minus (time in market × buy & hold log return), per year. Always in cash = 0, always holding = 0, random trading < 0. Positive only if the net is in the coin during the better hours. The GA's score (`fitness.score`). |
| **ANN** | Artificial Neural Network. Here a small 9-6-3 network: 9 inputs, 6 hidden neurons, 3 outputs. |
| **argmax** | "Index of the biggest value". The output neuron with the highest value wins: 0 = BUY, 1 = HOLD, 2 = SELL. |
| **backtest** | Replay old candles and pretend to trade them, to see how a strategy would have done. |
| **basket (equal-weight)** | 1/9 of the money in each of the 9 coins. "Buy & hold basket" buys them all at the start and never sells; it is the market benchmark. |
| **buy & hold** | Buy at the start, never sell. The simplest benchmark: a strategy that can't beat it is not worth running. |
| **candle** | One time slot of price data (here 1 hour): Open, High, Low, Close prices and Volume. |
| **CCXT** | CryptoCurrency eXchange Trading library. Freqtrade uses it to talk to exchanges. |
| **cooldown** | A pause after a stoploss exit during which the bot may not buy that coin again (`--cooldown-hours`). Freqtrade's version is the StoplossGuard protection. |
| **data snooping** | Fooling yourself by looking at the same test data many times while trying ideas: sooner or later one looks good by luck. |
| **distrobox** | Tool that runs another Linux (here Ubuntu 24.04) inside SteamOS, so normal `apt`/`pip` installs don't touch the read-only system. |
| **drawdown (DD)** | Drop from the highest point reached so far. Max drawdown = the worst one. |
| **dry-run** | Freqtrade paper trading: live prices, fake money, no real orders. |
| **elitism** | The best N genomes go to the next generation unchanged, so the best result is never lost. |
| **EMA** | Exponential Moving Average. An average where recent candles count more. `ema20` ≈ last 20 candles. |
| **exchange** | The website that actually buys and sells coins (Binance, Kraken, ...). |
| **feather** | Fast binary file format for tables. Freqtrade stores candles in `.feather` files. |
| **feature** | One input number for the network, computed from the candles (see `features.py`). |
| **fee breakeven** | The highest fee per side at which a strategy still has positive timing skill. Ours is below 0.05%; Kraken charges 0.40 to 0.80%. |
| **fee per side** | Cost of each buy or each sell, as a fraction (0.001 = 0.1%). A round trip pays it twice. |
| **fitness** | The single score the genetic algorithm tries to maximise (`fitness.score()`). |
| **Freqtrade (FT)** | Free, open-source Python trading bot. Gives us backtesting, dry-run and live trading. |
| **GA** | Genetic Algorithm: keep the best, breed (crossover), mutate, repeat. |
| **genome** | The flat list of all 81 weights and biases of one network. Same layout as the ESP32 C++ library. |
| **HBAR** | The coin of the Hedera network. |
| **informative pair** | Freqtrade's way to let a strategy read another coin's candles, e.g. BTC's trend while trading SOL. |
| **IStrategy** | Freqtrade's base class for strategies ("I" = interface). |
| **log return** | `log(price_now / price_before)`. Adds up nicely over time; ≈ percent change for small moves. |
| **long / flat** | Long = holding the coin. Flat = holding cash. We never short (bet on price going down). |
| **maker / taker fee** | Exchange fees. A taker order fills at once against waiting orders (Kraken, lowest tier: 0.80%). A maker order waits in the order book until someone fills it (0.40%). Paid on every buy and every sell. |
| **numba / JIT** | numba is a Python library (BSD license) that compiles a Python function to machine code the first time it runs (JIT = Just-In-Time). Makes the backtest loop about 100× faster. Optional. |
| **OHLCV** | Open, High, Low, Close, Volume: the five numbers in a candle. |
| **out-of-sample (OOS)** | Data the GA did not train on (here: validate and test). Only out-of-sample results count as evidence. |
| **overfitting** | The model memorises the past instead of learning something that still works later. |
| **pair** | What is traded against what, e.g. `BTC/USDT` = Bitcoin priced in USDT. |
| **piece** | The score cuts every coin's history into 90-day pieces and wants the net to do well in all of them, not just on average. |
| **pip** | Python's package installer. |
| **ROI** | Return On Investment. Freqtrade's `minimal_roi` is a take-profit table; ours is switched off. |
| **round trip** | One buy plus its sell. Freqtrade counts trades this way. |
| **RSI** | Relative Strength Index, 0 to 100. Above 70 often called overbought, below 30 oversold. |
| **seed** | The starting number of the random number generator. Different seeds give different evolutions; if they disagree a lot, the result is luck. |
| **Sharpe ratio** | Average return divided by how much it wobbles. Higher = smoother gains. `sharpe_like` is our version. |
| **slippage** | The difference between the price a bot expects and the price it really gets, usually 0.05 to 0.3% per trade. |
| **slow inputs** | The 9 inputs in `features_slow.py`: they look back days to months (`--inputs slow`), against hours for the fast inputs in `features.py`. |
| **SMA** | Simple Moving Average: the plain average of the last N closes. `sma200d` = the 200-day average, the classic long-term trend line. |
| **spot** | Buying the real coin (no borrowing, no futures). |
| **stake** | The amount of money put into one trade. `"unlimited"` = split the wallet between open trades. |
| **stoploss** | Automatic sell when a trade is down a set amount. Ours is 8% and the network can't override it. |
| **StoplossGuard** | A Freqtrade protection that locks a coin for a while after a stoploss. |
| **tanh** | Hyperbolic tangent. Squashes any number smoothly into -1..+1. Used in the hidden layer and on the features. |
| **timerange** | Freqtrade date filter, `YYYYMMDD-YYYYMMDD`. An empty side means "from the start" / "until now". |
| **train / validate / test** | 60/20/20 split of history. Evolve on train, pick the champion on validate, look at test once at the end. |
| **USDT** | Tether, a "stablecoin" meant to stay at 1 US dollar. Most exchange pairs are priced in it. |
| **venv** | Python virtual environment: a private folder of Python libraries for one project. |
| **volatility** | How much the price wobbles; here the standard deviation of hourly log returns over 24 hours. |
| **volatility sizing** | Putting less money in a trade when the coin moves wildly, so every trade carries about the same risk. Not added yet. |
| **vote (ensemble)** | Several nets decide together: BUY or SELL only when more than half agree, otherwise HOLD (`neuro_engine.vote`). |
| **walk-forward** | Re-train regularly on a rolling window of recent history, then trade the next period. |
| **weight perturbation** | Add small random noise to every weight and re-test. If the result collapses, the net was balanced on a knife edge (overfit). |
| **z-score** | How many standard deviations a value is away from its recent average. |
