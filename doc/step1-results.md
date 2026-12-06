# Step 1 results: does Freqtrade agree with fitness.py?

Run on the Steam Deck (`dev` box, Python 3.12.3, Freqtrade 2026.11, CCXT 4.5.96), 2026-12-06,
following [steam-deck-setup.md](steam-deck-setup.md). No code changes were needed.

**Short answer: yes, they agree.** Same returns, same trades, same entry times.
**But the evolved network is overfit:** good on the years it trained on, worse than buy & hold on the test period.

## Data

- Exchange: Binance (public data, no API key). Trading will use Kraken; Binance is only the source of long history (see steam-deck-setup.md, step 4).
- 8 pairs: BTC, ETH, SOL, BNB, XRP, ADA, AVAX, LINK, all `/USDT`, 1-hour candles. HBAR/USDT was added afterwards, same range and candle count.
- 2022-12-01 00:00 → 2026-12-06 22:00 UTC, 35,206 candles per pair.

## Evolution (BTC only, 80 generations, 44 s)

| Split | Dates (UTC) | Return | Buy & hold | Max DD | Trades* | In market |
|---|---|---|---|---|---|---|
| train | 2022-12-02 → 2025-04-29 | +441.6% | +452.5% | 15.1% | 36 | 36% |
| validate | 2025-04-29 → 2026-02-16 | -7.5% | -27.2% | 14.2% | 16 | 23% |
| test | 2026-02-16 → 2026-12-06 | **-37.9%** | -33.2% | 41.9% | 10 | 29% |

\* fitness.py counts a buy and a sell as 2. The champion came from generation 18
(validation score -0.798). evolve.py printed its "big train → test gap: likely overfit" warning.
The resulting weights are in `user_data/strategies/trader_weights.json` / `.h`.

## Freqtrade vs fitness.py (BTC only, `compare_with_freqtrade.py`)

DD = drawdown. "Round trips" = one buy plus its sell.

**(a) Test period, no stoploss** (same rules as fitness.py)

| | fitness.py | Freqtrade |
|---|---|---|
| total return | -37.9% | -37.9% |
| buy & hold | -33.4% | -33.5% |
| max drawdown | 41.9% | 37.9% (41.9% wallet-based) |
| round trips | 5 | 5 |
| time in market | 29% | 29% |

Entry times matched 5 of 5; all exits were the network's SELL signal.
The drawdown gap is only how it is measured: Freqtrade's headline figure uses closed
trades, its wallet-based figure is 41.9%, same as fitness.py.

**(b) Test period, with the 8% stoploss**

| | fitness.py | Freqtrade |
|---|---|---|
| total return | -37.9% | -25.6% |
| max drawdown | 41.9% | 25.6% |
| round trips | 5 | 5 |

Exits: 3 by stoploss, 2 by SELL signal. The stoploss saved 12 points, but all 5 trades lost.
fitness.py has no stoploss, so here the two are *expected* to differ.

**(d) Full history, no stoploss**

| | fitness.py | Freqtrade |
|---|---|---|
| total return | +211.5% | +211.7% |
| buy & hold | +169.8% | +166.8% |
| max drawdown | 45.2% | 42.8% |
| round trips | 31 | 31 |
| time in market | 32% | 32% |

Entry times matched 31 of 31. Freqtrade starts at 2022-12-11 because it skips its
250 warm-up candles; that explains the small buy & hold difference.

## All 8 coins, normal config (test period, 8% stoploss, 1000 USDT wallet)

| Pair | Trades | Avg % | Total USDT | Total % | Win / Loss |
|---|---|---|---|---|---|
| LINK | 3 | +5.03 | +17.53 | +1.75 | 3 / 0 |
| ETH | 6 | +1.80 | +14.18 | +1.42 | 3 / 3 |
| SOL | 2 | -1.16 | -2.85 | -0.28 | 0 / 2 |
| AVAX | 4 | -1.70 | -8.60 | -0.86 | 2 / 2 |
| XRP | 3 | -3.91 | -14.48 | -1.45 | 1 / 2 |
| BNB | 6 | -2.17 | -16.56 | -1.66 | 2 / 4 |
| BTC | 5 | -5.68 | -33.19 | -3.32 | 0 / 5 |
| ADA | 5 | -6.66 | -40.21 | -4.02 | 0 / 5 |
| **Total** | **34** | **-2.05** | **-84.17** | **-8.42** | **11 / 23** |

HBAR, run on its own afterwards on the same period: 5 trades, -1.21% of the wallet (2 wins / 3 losses, 1 stoploss),
while HBAR itself fell 51%.

1000 → 915.83 USDT (-8.4%) while the market fell 34.3%. Max drawdown 13.1% (wallet).
Profit factor 0.45 (gains ÷ losses). Exits: 21 SELL signal, 11 stoploss (-107.6 USDT), 2 still open at the end.
It lost less than the market mainly because it sat in cash most of the time, not because it picked good trades.

## What this tells us

1. **The plumbing is right.** Freqtrade and fitness.py implement the same rules, so the GA
   is optimising what Freqtrade will actually trade. Step 1's check passes.
2. **The network memorised 2023-2024.** It matched buy & hold in training (a bull market) and
   lost more than buy & hold in the 2026 test period on BTC. This is the overfitting the
   hand-down notes warned about: the past doesn't always explain the future.
3. **For step 2:** score against buy & hold (and not reward hiding in cash), evolve across all
   8 coins at once, consider adding the stoploss to fitness.py so the GA "knows" about it,
   and test on periods that include both a crash and a rally.
