# Glossary

Short names and jargon used in this project, in alphabetical order.
Each code file also explains its own abbreviations at the top.

| Term | Meaning |
|---|---|
| **ANN** | Artificial Neural Network. Here a small 9-6-3 network: 9 inputs, 6 hidden neurons, 3 outputs. |
| **argmax** | "Index of the biggest value". The output neuron with the highest value wins: 0 = BUY, 1 = HOLD, 2 = SELL. |
| **backtest** | Replay old candles and pretend to trade them, to see how a strategy would have done. |
| **buy & hold** | Buy at the start, never sell. The simplest benchmark: a strategy that can't beat it is not worth running. |
| **candle** | One time slot of price data (here 1 hour): Open, High, Low, Close prices and Volume. |
| **CCXT** | CryptoCurrency eXchange Trading library. Freqtrade uses it to talk to exchanges. |
| **distrobox** | Tool that runs another Linux (here Ubuntu 24.04) inside SteamOS, so normal `apt`/`pip` installs don't touch the read-only system. |
| **drawdown (DD)** | Drop from the highest point reached so far. Max drawdown = the worst one. |
| **dry-run** | Freqtrade paper trading: live prices, fake money, no real orders. |
| **elitism** | The best N genomes go to the next generation unchanged, so the best result is never lost. |
| **EMA** | Exponential Moving Average. An average where recent candles count more. `ema20` ≈ last 20 candles. |
| **exchange** | The website that actually buys and sells coins (Binance, Kraken, ...). |
| **feather** | Fast binary file format for tables. Freqtrade stores candles in `.feather` files. |
| **feature** | One input number for the network, computed from the candles (see `features.py`). |
| **fee per side** | Cost of each buy or each sell, as a fraction (0.001 = 0.1%). A round trip pays it twice. |
| **fitness** | The single score the genetic algorithm tries to maximise (`fitness.score()`). |
| **Freqtrade (FT)** | Free, open-source Python trading bot. Gives us backtesting, dry-run and live trading. |
| **GA** | Genetic Algorithm: keep the best, breed (crossover), mutate, repeat. |
| **genome** | The flat list of all 81 weights and biases of one network. Same layout as the ESP32 C++ library. |
| **HBAR** | The coin of the Hedera network. |
| **IStrategy** | Freqtrade's base class for strategies ("I" = interface). |
| **log return** | `log(price_now / price_before)`. Adds up nicely over time; ≈ percent change for small moves. |
| **long / flat** | Long = holding the coin. Flat = holding cash. We never short (bet on price going down). |
| **OHLCV** | Open, High, Low, Close, Volume: the five numbers in a candle. |
| **overfitting** | The model memorises the past instead of learning something that still works later. |
| **pair** | What is traded against what, e.g. `BTC/USDT` = Bitcoin priced in USDT. |
| **pip** | Python's package installer. |
| **ROI** | Return On Investment. Freqtrade's `minimal_roi` is a take-profit table; ours is switched off. |
| **round trip** | One buy plus its sell. Freqtrade counts trades this way. |
| **RSI** | Relative Strength Index, 0 to 100. Above 70 often called overbought, below 30 oversold. |
| **Sharpe ratio** | Average return divided by how much it wobbles. Higher = smoother gains. `sharpe_like` is our version. |
| **spot** | Buying the real coin (no borrowing, no futures). |
| **stake** | The amount of money put into one trade. `"unlimited"` = split the wallet between open trades. |
| **stoploss** | Automatic sell when a trade is down a set amount. Ours is 8% and the network can't override it. |
| **tanh** | Hyperbolic tangent. Squashes any number smoothly into -1..+1. Used in the hidden layer and on the features. |
| **timerange** | Freqtrade date filter, `YYYYMMDD-YYYYMMDD`. An empty side means "from the start" / "until now". |
| **train / validate / test** | 60/20/20 split of history. Evolve on train, pick the champion on validate, look at test once at the end. |
| **USDT** | Tether, a "stablecoin" meant to stay at 1 US dollar. Most exchange pairs are priced in it. |
| **venv** | Python virtual environment: a private folder of Python libraries for one project. |
| **volatility** | How much the price wobbles; here the standard deviation of hourly log returns over 24 hours. |
| **walk-forward** | Re-train regularly on a rolling window of recent history, then trade the next period. |
| **z-score** | How many standard deviations a value is away from its recent average. |
