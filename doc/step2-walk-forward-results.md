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

## Round 2: how much to stake, and how long to hold (same nets, no new evolution)

Four variants, run on exactly the nets and signals above (the genomes are saved by
`walk_forward.py --cache`, so nothing was re-evolved). Each one is a new trial in
[trial-log.md](trial-log.md) (now 45 in total).

- `fraction`: each of the 15 nets trades its own 1/15 of the coin's money, so the stake grows
  with the number of nets that are in (research idea A1).
- `voltarget`: the vote, but each trade's stake = min(1, target ÷ the coin's 30-day volatility
  at entry) × the coin's money. Target = median 30-day volatility of all 9 coins over the data
  known before the piece. Never more than the normal stake (research idea 17).
- `volexit`: the vote, but forced to cash while the coin's 30-day volatility is above the 80th
  percentile of its own past year (research idea A2; 80 chosen before testing).
- `minhold`: `voltarget`, plus a minimum hold: after a buy, stay in at least 7 days; after a
  SELL signal, stay out at least 7 days. The 8% stoploss still fires any time (research
  idea 32; 7 days chosen before testing, from a study where crypto bull/bear regimes last
  16 to 26 days on average).

```
python neuroevo/walk_forward.py user_data/data/binance --seeds 15 --seed 100 --cache wf.json
python neuroevo/stake_variants.py user_data/data/binance --cache wf.json    # ~2 s
```

| Test piece | B&H | vote | fraction | voltarget | volexit | minhold |
|---|---|---|---|---|---|---|
| 2024-04-01 → 2024-08-01 | -20.4% | -14.7% | -16.9% | -12.5% | -14.3% | -12.0% |
| 2024-08-01 → 2024-12-01 | +90.1% | +63.8% | +54.0% | +69.6% | +17.2% | +80.2% |
| 2024-12-01 → 2025-04-01 | -31.2% | -16.5% | -17.8% | -11.0% | -9.0% | -11.4% |
| 2025-04-01 → 2025-08-01 | +36.2% | +24.6% | +15.8% | +21.5% | +19.7% | +14.8% |
| 2025-08-01 → 2025-12-01 | -22.6% | -4.0% | -5.3% | -3.7% | -4.6% | -6.4% |
| 2025-12-01 → 2026-04-01 | -29.8% | -14.6% | -14.0% | -14.3% | -14.6% | -5.8% |
| 2026-04-01 → 2026-08-01 | -16.6% | -3.9% | -5.2% | -3.8% | -3.9% | -4.0% |
| 2026-08-01 → 2026-12-01 | -5.4% | +9.9% | +14.2% | +10.0% | +11.2% | +6.7% |

| Variant | Return | Sharpe/yr | Max drawdown | Up-capture | Down-capture | Exposure | Round trips | Deflated Sharpe (45 trials) |
|---|---|---|---|---|---|---|---|---|
| vote | +25.7% | 0.43 | 42.9% | 69% | 35% | 24% | 269 | 6% |
| fraction | +7.4% | 0.23 | 36.7% | 57% | 38% | 28% | 333 | 3% |
| voltarget | +40.0% | 0.60 | 37.4% | 71% | 29% | 22% | 269 | 10% |
| volexit | -4.9% | 0.04 | 39.0% | 29% | 28% | 20% | 242 | 1% |
| **minhold** | **+45.7%** | **0.66** | **34.9%** | **71%** | **24%** | 23% | **213** | 12% |
| buy & hold basket | -39.2% | 0.03 | 68.0% | 100% | 100% | 100% | 0 | - |

Exposure = average stake × share of days in the coin. Round trips = all 9 coins, all 8 pieces.

What it means:

- **`voltarget` passes the research thread's bar** (better Sharpe, lower drawdown, return not
  worse): +40.0% vs +25.7%, Sharpe 0.60 vs 0.43, and down-capture 29% now meets the ≤ 30% bar.
  Why it works here: the vote's worst trades are the ones it opens right after a volatility
  spike, which the 8% stop then closes at a loss. For example, XRP from December 2024 to
  January 2025 had six stopped-out trades opened at stakes of 0.36 to 0.66. The average stake
  stays high (0.83 to 1.00 per coin), so it barely changes the good trades.
- **`minhold` passes too, on top of it**: +45.7%, Sharpe 0.66, drawdown 34.9%, down-capture
  24%, with a fifth fewer round trips (213 vs 269), so fewer fees. It kept more of the
  late-2024 rally (+80% of +90%) and lost less in early 2026, but did worse in the mid-2025
  rally (+14.8% vs +21.5%): not better everywhere.
- **`fraction` fails.** Letting single nets trade on their own brings back the noise the vote
  filters out (+7.4%).
- **`volexit` fails.** Cash during high volatility also misses the rallies, which are volatile
  too (up-capture 29%; +17% of the +90% late-2024 rally).
- **Still not proof.** The deflated Sharpe rises only to 12%, and both rules were tested on
  the same 2.7 years as everything else. `NeuroEvoSlowVolStrategy.py` implements both for
  Freqtrade; it is not a paper bot, and the running `neuroevo-slow` bot is unchanged.
