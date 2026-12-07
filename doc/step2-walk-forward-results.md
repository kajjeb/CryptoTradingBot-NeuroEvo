# Step 2: walk-forward test of the slow daily vote (2026-12-07)

## The question

Round 3 found the first skill after fees: the 15-net daily vote made +12% while the market
fell 37% (test period 2026-02 → 2026-12). But that was **one** test period, the market only
fell during it, and we had looked at it many times while choosing the design.

Walk-forward asks the same question eight times, each time using only what was known then:

```
period k:  [ train: everything before ][ validate: 4 months ][ test: next 4 months ]
period k+1 starts 4 months later; training grows (an "expanding window")
```

For every test piece the vote is evolved again from scratch (15 seeds, fee 0 while evolving,
0.40% maker fee per side charged in the test, 8% stoploss, 24 h cooldown after a stop: the
same recipe as the `neuroevo-slow` paper bot). The eight 4-month test pieces are then glued
together into one out-of-sample record, 2024-04-01 → 2026-12-06, which covers two rallies
(2024-08 → 2024-12, 2025-04 → 2025-08), several falls and a sideways stretch.

Next to it, on exactly the same days, fee, stoploss and cooldown, three simple rules the
research thread proposed (if one does as well as the vote, it should win: fewer knobs):

- `sma200`: hold each coin while its daily close is above its 200-day average
- `sma50`: the same with the 50-day average
- `btc200`: hold every coin while Bitcoin is above its own 200-day average

```
python neuroevo/walk_forward.py user_data/data/binance --seeds 15 --seed 100   # ~12 min, cloud
```

## Each test piece (equal-weight 9-coin basket, after fees)

| Test piece | B&H basket | Vote | sma200 | sma50 | btc200 | Vote in market | Vote trades | Coins with vote alpha > 0 |
|---|---|---|---|---|---|---|---|---|
| 2024-04-01 → 2024-08-01 | -20.4% | -14.7% | -23.7% | -19.4% | -35.7% | 34% | 60 | 2 / 9 |
| 2024-08-01 → 2024-12-01 | +90.1% | +63.8% | +64.7% | +62.9% | +63.2% | 65% | 60 | 5 / 9 |
| 2024-12-01 → 2025-04-01 | -31.2% | -16.5% | -46.6% | -21.4% | -54.1% | 16% | 32 | 2 / 9 |
| 2025-04-01 → 2025-08-01 | +36.2% | +24.6% | +5.0% | +20.2% | +25.9% | 34% | 43 | 7 / 9 |
| 2025-08-01 → 2025-12-01 | -22.6% | -4.0% | -15.9% | +2.0% | -19.1% | 4% | 9 | 2 / 9 |
| 2025-12-01 → 2026-04-01 | -29.8% | -14.6% | -1.1% | -18.1% | +0.0% | 13% | 36 | 0 / 9 |
| 2026-04-01 → 2026-08-01 | -16.6% | -3.9% | +0.0% | -12.3% | +0.0% | 4% | 11 | 1 / 9 |
| 2026-08-01 → 2026-12-01 | -5.4% | +9.9% | -6.9% | +27.9% | -2.4% | 22% | 18 | 8 / 9 |

## All eight pieces glued together (one out-of-sample record, 2024-04 → 2026-12)

| Strategy | Return | Sharpe/yr | Max drawdown | Up-capture | Down-capture | Agrees with vote |
|---|---|---|---|---|---|---|
| **vote** | **+25.7%** | **0.43** | 42.9% | 69% | 35% | - |
| sma200 | -45.5% | -0.41 | 62.4% | 53% | 72% | 61% |
| sma50 | +16.1% | 0.33 | 40.1% | 75% | 43% | 71% |
| btc200 | -52.1% | -0.35 | 63.8% | 69% | 86% | 60% |
| buy & hold basket | -39.2% | 0.03 | 68.0% | 100% | 100% | - |

Up/down-capture are summed over every coin and test piece where that coin's buy & hold rose
(up) or fell (down). "Agrees" = share of days the vote and the rule were both in the coin or
both in cash.

Deflated Sharpe of the vote: **6%** chance its real Sharpe is above 0 once we allow for the
~40 configurations tried in step 2 (76% if it had been the only one tried).

## What it means

- **The result held up beyond the one bear test.** Re-evolved eight times with only past data,
  the vote beat buy & hold in 7 of 8 pieces and over the whole record (+25.7% vs −39.2%),
  with the lowest drawdown but one and the best Sharpe.
- **It does not only win by sitting in cash.** Up-capture 69%: in rising pieces it kept about
  two thirds of the gain (e.g. +63.8% of +90.1%, +24.6% of +36.2%). Down-capture 35%: it took
  about a third of the falls. The research thread's pass bar was ≥ 40% up and ≤ 30% down:
  up passes clearly, down just misses.
- **It is not a disguised trend rule, but the 50-day rule is close.** Agreement with the best
  rule (sma50) is 71%, well below the 90% that would make the rule a stand-in. sma50 made
  +16.1% with similar drawdown. The vote beat all three rules in only 2 of the 8 pieces; each
  rule wins somewhere. The 200-day rules lose badly: they whipsaw on these coins.
- **Statistically, it is still weak.** 2.7 years of daily returns is short, and after counting
  the configurations we tried before this one, the deflated Sharpe gives only a 6% chance the
  real Sharpe is above 0. The honest reading: promising, not proven. This is exactly what the
  paper trade is for.

## Caveats

- One data source (Binance history), 9 coins that all move with Bitcoin: the 9 coins are far
  from 9 independent tests.
- Each test piece restarts the basket at 1/9 per coin; a real account would drift between
  rebalances.
- The rules use the same 8% stoploss and 24 h cooldown as the vote, so they are not exactly
  the textbook rules (the paper bot `trend50` has no cooldown).
