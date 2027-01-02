# Step 2 results: can the net beat buy & hold?

Run in the cloud on 2026-12-07, on the same 9-coin Binance 1h history as step 1
(copied from the Steam Deck, 2022-12-01 → 2026-12-06). Python 3.13, numpy, numba 0.68.

**Short answer: no.** With the new score, real Kraken fees and all 9 coins, the GA finds
no net that times the market better than chance on data it hasn't seen. Its best answer is to
trade almost never. Even with **zero** fees, the skill it finds on the training years doesn't
carry into the 2026 test period. The plumbing works and the score can no longer be fooled.
The 9 inputs (`features.py`) just don't seem to hold a signal that lasts.

## What changed

| | Step 1 | Step 2 |
|---|---|---|
| Score | smoothness − 2 × drawdown − trades | **timing skill (alpha)** compared with buy & hold, see below |
| Coins | BTC only | **all 9 at once**, one net |
| Seasons | one long period | every coin cut into **90-day pieces**; score = mean − ½ spread of all pieces |
| Fee | 0.1% per side | **0.80%** per side (Kraken taker, lowest tier); report also at 0.40% (maker) |
| Stoploss | only in Freqtrade | **8% stoploss inside the backtest** too, filled the way Freqtrade fills it |
| Report | train / validate / test, BTC | each coin, the 9-coin basket, cash, plus the **worst 60-day crash** and **best 60-day rally** found in the out-of-sample data |

**Timing skill (alpha)** = strategy log return − time in market × buy & hold log return, per year.
Always in cash scores 0, and always holding scores 0. Random in-and-out trading scores below 0,
because it pays fees for nothing. A positive score means the net held the coin during better-than-average
hours. Sitting in cash can no longer win, and copying the market can't either.

The pieces all use the time in market of the whole period, so their alphas add up to the whole-period
alpha. An earlier version gave each piece its own time in market. A net could then score well while
sitting in the coin through a falling quarter and in cash through a rising one. Validation scores of
+0.14 came with real alpha of −0.43, so it was fixed before these runs.

## Experiments

80 generations, 60 nets per generation, ~100 s each (1h) or ~20 s (4h). "OOS" = out-of-sample:
validate (2025-04-29 → 2026-02-16, basket −32%) and test (2026-02-16 → 2026-12-06, basket −37%).
Alpha is the mean over the 9 coins, per year.

| Run | Candles | Fee / side | Seed | Train alpha | Validate alpha | Test alpha | Test basket (net vs B&H) | What the net learned |
|---|---|---|---|---|---|---|---|---|
| default | 1h | 0.80% | 42 | −0.01 | −0.48 | −0.12 | −41.9% vs −36.7% | hold almost always, stopped out and re-buys |
| | 1h | 0.80% | 7 | −0.01 | −0.00 | −0.03 | −2.5% vs −36.7% | almost never trade |
| | 4h | 0.80% | 42 | −0.03 | −0.03 | −0.03 | −2.5% vs −36.4% | almost never trade |
| | 4h | 0.80% | 7 | −0.04 | −0.03 | −0.02 | −1.3% vs −36.4% | almost never trade |
| maker fee | 1h | 0.40% | 42 | +0.01 | −0.38 | −0.03 | −36.4% vs −36.7% | hold almost always |
| step-1 fee | 1h | 0.10% | 42 | +0.00 | +0.00 | −0.01 | −0.5% vs −36.7% | almost never trade |
| no fee | 1h | 0% | 42 | **+0.20** | +0.03 | −0.06 | −6.2% vs −36.7% | real trading, skill fades |
| no fee | 4h | 0% | 42 | **+0.50** | **+0.32** | −0.20 | −32.4% vs −36.4% | real trading, skill gone in test |
| step-1 weights | 1h | 0.80% | – | −0.06 | −0.15 | −0.13 | −13.6% vs −36.7% | (BTC net from step 1, re-scored) |

How to read it:
- **With real fees, the GA can't even find skill on the training years.** Its best answer is a net
  that trades about once a year and scores just below 0, which is what fees alone cost.
- **Without fees it does find skill in training**, up to +0.50 a year, and on 4h candles some of
  it survives the validation period. In the test period it's gone. That is overfitting: the net
  learned something true about 2023–2025 that stopped being true in 2026.
- **"Net basket beat the B&H basket" is not skill here.** It only means the net sat in cash while
  the market fell 37%. The alpha column catches that. A net that sits in cash also misses rallies:
  in the best 60 days out-of-sample (2025-06-23 → 2025-08-22, basket +66%) most runs made about 0%.
- **The stoploss doesn't help when the net buys straight back.** The default run was stopped out
  57 times in the test period but stayed in the market 99% of the time: it re-bought on the next
  candle and still had a 56% drawdown.

Earlier experiments on daily candles (old version of the piece scoring) found nothing either:
the GA picked a net from generation 0 to 9.

## What this tells us

1. **The new scoring works as intended.** It can't be gamed by sitting in cash, it scores all
   coins and seasons, and it gives an honest "no" instead of a flattering backtest.
2. **Kraken's fees at your tier (0.80% / 0.40% per side) make short-term trading very hard.**
   One buy plus one sell costs 0.8 to 1.6%. A strategy needs big, reliable moves to pay that,
   which favours fewer, longer trades: 4h or daily decisions, not hourly. Fees drop with volume
   or with assets held on Kraken (tier 2 at $2.5K of 30-day volume: 0.30% / 0.60%).
3. **The 9 inputs don't seem to carry a lasting signal.** Even fee-free, the skill doesn't reach 2026.
   More generations won't fix that; it would only memorise better.

## Ideas for the next round (not done yet)

- **Different inputs**: slower trend inputs (days to weeks instead of hours), a "currently holding"
  input, or the market as a whole (BTC's trend as an input to every coin).
- **A cooldown after a stoploss** (Freqtrade's `CooldownPeriod` protection), so a stop actually ends the trade.
- **Maker orders only**: Freqtrade can place limit orders, which would halve the fee.
- **Benchmark first**: in step 3, paper-trade the buy & hold basket and a stock Freqtrade
  strategy alongside the net, so a "no skill" net can be seen for what it is.
- **Freqtrade check of the stoploss model** on the Deck (see below) before trusting any number above.

## Freqtrade check of the new backtest (done 2026-12-07)

`fitness.py` now models the 8% stoploss. Checked against Freqtrade 2026.11 on the Deck
(Python 3.12.3, CCXT 4.5.96), test period `20260216-`, fee 0.80% per side, step 1 weights,
one coin with all the money in each trade (`compare-single-pair.json`):

```bash
freqtrade backtesting -c config/config.example.json -c config/history-binance.json \
    -c config/compare-single-pair.json -s NeuroEvoStrategy --fee 0.008 \
    -p BTC/USDT --timerange 20260216-
python neuroevo/compare_with_freqtrade.py --pair BTC/USDT --timerange 20260216- --fee 0.008
```

| Run | Total return (fitness.py / Freqtrade) | Max DD | Round trips | Stoploss exits | In market | Entry times matched |
|---|---|---|---|---|---|---|
| BTC, 8% stoploss | −30.6% / −30.8% | 31.9% / 30.8% | 5 / 5 | 3 / 3 | 28% / 28% | 5 of 5 |
| BTC, no stoploss | −42.1% / −42.3% | 43.5% / 42.3% | 5 / 5 | 0 / 0 | 29% / 29% | 5 of 5 |
| ETH, 8% stoploss | +0.5% / +0.5% | 21.9% / 15.9% | 6 / 6 | 1 / 1 | 29% / 29% | 6 of 6 |
| ADA, 8% stoploss | −34.1% / −34.3% | 34.5% / 34.3% | 5 / 5 | 3 / 3 | 5% / 5% | 5 of 5 |

**They agree.** The trades, the stoploss exits and the entry times are all the same. Returns differ
by 0.2 points at most. The drawdown gap (largest on ETH) is how it's measured: Freqtrade's
headline figure only looks at closed trades, while fitness.py follows the account hour by hour
(the same gap as in step 1).

(Buy & hold fell 28 to 55% on these coins, so the step 1 weights lost less. That's from sitting in
cash 71 to 95% of the time, not skill: the alpha column in the tables above shows it.)

## Weights

`user_data/strategies/trader_weights.json` / `.h` are still the step 1 BTC weights: no step 2 net
is worth paper trading, so they weren't replaced. (Running `evolve.py` used to overwrite them locally; since PR #20 it
saves to `user_data/candidate.json` instead.)

## Reproduce

```bash
python neuroevo/evolve.py user_data/data/binance                      # default row
python neuroevo/evolve.py user_data/data/binance --candle-hours 4 --seed 7
python neuroevo/evolve.py user_data/data/binance --fee 0              # "no fee" row
python neuroevo/report.py user_data/data/binance                      # report for the saved weights
```

Kraken fee source: <https://www.kraken.com/ca/pro/fees> (new tiers since 2026-07-09).
