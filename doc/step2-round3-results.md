# Step 2, round 3: slow inputs

Run in the cloud on 2026-12-07, same 9-coin Binance history, same calendar splits as before
(train 2022-12 → 2025-04, validate → 2026-02, test 2026-02-15 → 2026-12-06).

**Short answer: the first real out-of-sample skill.** A second set of 9 inputs that look back
days to months (`user_data/strategies/features_slow.py`), with **one decision per day**, gives
nets that time the market better than chance on data they never saw, **after Kraken's 0.40%
maker fee**. 15 out of 15 evolutions are positive in validation and 14 of 15 in the test period.
It is not a money machine: it mostly wins by being out of the market in falls, and it misses
part of every rally. It has only been tested on one 10-month bear market. The paper trade is the
real test.

## The 9 slow inputs

Same 9-6-3 network, only the meaning of the 9 inputs changes. Every lookback is in days, so the
inputs mean the same thing on 4h or daily candles. Each one is divided by the coin's typical
daily move, then squashed into −1..+1 like before.

| Input | What it measures |
|---|---|
| `ret_7d`, `ret_30d` | Price change over a week and a month (momentum) |
| `dist_sma50d`, `dist_sma200d` | How far the price is above or below its 50-day and 200-day average (the classic trend lines) |
| `sma50d_slope` | Whether the 50-day average is rising or falling (10-day change) |
| `dd_90d` | How far below its highest price of the last 90 days the coin is |
| `vol_regime` | Is the coin calmer or wilder than over the last 3 months |
| `btc_dist_sma50d`, `btc_ret_30d` | The same trend measures on **Bitcoin**, given to every coin: crypto coins tend to follow BTC |

The 200-day average needs 200 days of history, so training starts in mid-2023 instead of 2022-12.

## Results

All runs: 8% stoploss, 24 h cooldown after a stoploss, score = mean − ½ spread over 90-day pieces.
"Vote" = all seeds' champions vote (BUY or SELL when more than half agree).

### First pass (5 seeds each)

| Run | Decisions | Fee evolved at | Best train score | Vote: test alpha at that fee |
|---|---|---|---|---|
| s4 | daily | 0.80% | −0.021 | +0.02 |
| s3 | daily | 0.40% | +0.120 | +0.01 |
| s2 | 4h | 0.80% | +0.072 | 0.00 (never trades) |
| s1 | 4h | 0.40% | +0.236 | 0.00 (never trades) |
| s8 | 12h | 0.40% | +0.069 | +0.07 |
| s5 | 4h | 0% | +0.366 | +0.32 |
| s6 | daily | 0% | +0.215 | +0.20 |

For the first time the GA finds **positive training scores at real fees**. The fast inputs never did.
Nets evolved **without** fees still trade rarely with these inputs, so they can pay fees afterwards.
The next step tests exactly that.

### Fresh seeds: evolve fee-free, then charge Kraken's fees

New seeds (100 to 114), so nothing above was tuned on them. Each seed's champion was picked on
validation, as always, then charged the real fee:

| Decisions | Seeds | Fee charged | Validate alpha > 0 | Test alpha > 0 | Median test alpha | Vote: test alpha | Vote: test basket (B&H −36.7%) |
|---|---|---|---|---|---|---|---|
| **daily** | 15 | **0.40%** (maker) | **15 / 15** | **14 / 15** | **+0.21** | **+0.31** (9 / 9 coins) | **+12.2%** |
| daily | 15 | 0.80% (taker) | 12 / 15 | 12 / 15 | +0.15 | – | – |
| 4h | 15 | 0.40% | 9 / 15 | 7 / 15 | −0.02 | −0.00 / −0.04 | −10.7% / −8.3% |
| 4h | 15 | 0.80% | 0 / 15 | 1 / 15 | −0.18 | – | – |

**Daily decisions survive the fee, 4h decisions don't.** 4h nets trade more often and the fee
eats the edge.

### The daily vote (15 nets) at 0.40% fee, every period

| Period | Dates (UTC) | Net basket | Buy & hold basket | Mean alpha/yr | Coins with alpha > 0 |
|---|---|---|---|---|---|
| train | 2023-06 → 2025-04-28 | +260.7% | +268.7% | +0.42 | 9 / 9 |
| validate | 2025-04-28 → 2026-02-15 | −9.0% | −32.5% | +0.02 | 5 / 9 |
| test | 2026-02-15 → 2026-12-06 | **+12.2%** | −36.7% | **+0.31** | **9 / 9** |
| worst 60 days | 2026-10-06 → 2026-12-05 | +0.0% (in cash) | −50.2% | 0.00 | – |
| best 60 days | 2025-06-23 → 2025-08-22 | +15.3% | +43.5% | −0.15 | 4 / 9 |

Test period per coin: every coin's alpha is positive (+0.07 LINK to +0.59 XRP). There were
45 round trips over 10 months for 9 coins (about one per coin every 2 months), 9 stoploss exits,
and 29% time in market. The basket's worst drop was 16.6%.

**Weight-perturbation check** (research idea 5). Every weight of all 15 nets was multiplied by
1 ± a random 10% or 20%, 10 times each. Test alpha stayed between +0.19 and +0.35 (10%) and between
+0.12 and +0.36 (20%). The result doesn't hang on exact weights, which is a good sign against overfitting.

## How much to trust this

For:
- 15 of 15 fresh seeds positive in validation, 14 of 15 in test, at a fee none of them trained with.
- Every one of the 9 coins positive in test, and the result survives ±20% weight noise.
- The rule is plausible: stay out when the coin and BTC are below their trend lines, get in when they turn up.

Against:
- **One test period, and it was a bear market.** Most of the gain is from sitting in cash
  (29% in market) while prices fell. The best 60-day rally caught only +15% of +44%, and in the
  2023–2025 bull market it only matched buy & hold. Alpha corrects for time in market, but a single
  regime is still a single regime.
- **The test period has now been looked at many times** across rounds 1 to 3 (different inputs,
  timeframes, fees). Each look is a small chance to fool ourselves. That's why the next test has to
  be on data nobody has seen: the paper trade, going forward.
- The validation period is weak (+0.02 alpha, 5 of 9 coins for the vote).
- Fees: this assumes limit (maker) orders at 0.40%. At the 0.80% taker fee it's weaker (12 of 15 seeds).

## Weights

`user_data/strategies/trader_weights_slow.json` holds all 15 nets (`vote_genomes`). Its feature list
is the slow one, so the current `NeuroEvoStrategy` refuses to load it by mistake.
`trader_weights_slow.h` holds the single best-on-validation net for the ESP32 (no vote).
`trader_weights.json` (step 1, used by the paper-trade bot) is unchanged.

## Freqtrade strategy and check (2026-12-07)

`user_data/strategies/NeuroEvoSlowStrategy.py` trades this vote in Freqtrade. It uses daily
candles, BTC as an informative pair, an 8% stoploss with a 1-day StoplossGuard lock, and limit
orders. It was checked on the Deck (Freqtrade 2026.11, Binance daily candles) against
`fitness.py`, test period `20260215-`, fee 0.40% per side, one coin at a time:

```bash
freqtrade backtesting -c config/config.example.json -c config/history-binance.json \
    -c config/compare-single-pair.json -s NeuroEvoSlowStrategy -i 1d --fee 0.004 \
    --enable-protections -p SOL/USDT --timerange 20260215-
python neuroevo/compare_with_freqtrade.py --inputs slow --timeframe 1d --cooldown-hours 24 \
    --fee 0.004 --strategy NeuroEvoSlowStrategy --pair SOL/USDT --timerange 20260215-
```

| Coin | Return (fitness.py / Freqtrade) | Round trips | Stoploss exits | In market | Entry times matched |
|---|---|---|---|---|---|
| BTC | +3.0% / +3.0% | 5 / 5 | 0 / 0 | 26% / 26% | 5 of 5 |
| SOL | +28.0% / +28.1% | 4 / 4 | 1 / 1 | 24% / 24% | 4 of 4 |
| XRP | +27.1% / +27.2% | 5 / 5 | 0 / 0 | 35% / 35% | 5 of 5 |
| ADA | −4.0% / −4.0% | 5 / 5 | 2 / 2 | 29% / 29% | 5 of 5 |
| AVAX | +23.0% / +23.2% | 6 / 6 | 2 / 2 | 28% / 27% | 6 of 6 |

**They agree trade for trade**, the stoploss lock included. (The compare's drawdown column
differs because Freqtrade's figure there only counts closed trades. Freqtrade's wallet-based
drawdown for BTC is 12.84%, the same as fitness.py's 12.8%.)

Freqtrade's own 9-coin backtest (normal config, money split over up to 9 trades, fee 0.40%):

| Period | Freqtrade result | Market change | Max drawdown (wallet) | Trades | Stoploss exits |
|---|---|---|---|---|---|
| test 2026-02-15 → 2026-12-06 | **+13.2%** | −35.5% | 16.6% | 45 (38% winners) | 9 (−8.3% of the account) |
| validate 2025-04-28 → 2026-02-15 | **−12.5%** | −33.4% | 28.8% | 66 (23% winners) | 25 (−23.7% of the account) |

The validation period lost money while still losing much less than the market. In that period
the stoploss cost more than the winning exits made. It's a reminder that the test period's
+13% is the good case.

The strategy is the sixth paper bot, `neuroevo-slow` (port 8096). It is the only bot with limit
orders and the 0.40% fee; see [step3-paper-trade.md](step3-paper-trade.md).

## Reproduce

```bash
python neuroevo/evolve.py user_data/data/binance --inputs slow --candle-hours 24 --cooldown-hours 24 \
    --fee 0 --seeds 15 --seed 100 --out /tmp/slow.json
python neuroevo/report.py user_data/data/binance --inputs slow --candle-hours 24 --cooldown-hours 24 \
    --fee 0.004 --weights /tmp/slow.json
```

About 75 seconds for 15 seeds on daily candles.
