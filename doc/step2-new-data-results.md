# Step 2: the frozen recipe on data no choice was made on (2026-12-07)

Every result before this was chosen while looking at the same 2023-2026 data of the same 9
coins (46 trials, [trial-log.md](trial-log.md)). This test uses Binance's public archive
(`neuroevo/binance_archive.py`, downloaded on the Deck): years and coins none of those
choices saw. Run on the Deck with `neuroevo/new_data_test.py` (17 minutes, 8 cores); the
round 1 rebuild on the Deck matched the cloud exactly (vote +25.7%).

- **Part A, 2019-04 → 2022-12**: the same walk-forward recipe (15 seeds, fee 0 while evolving,
  4-month pieces) re-evolved on the 6 coins that existed then (BTC ETH BNB XRP ADA LINK).
  Covers the March 2020 crash, the 2020-21 bull run and the 2022 bear. Tested on those 6
  coins, on 8 coins it never trained on (LTC DOT ATOM DOGE TRX BCH XLM ETC) and on 2 coins
  that died (LUNA, cut at its May 2022 crash; FTT, Nov 2022).
- **Part B, 2024-04 → 2026-10**: the round 1 nets (trained on our 9 coins) on the 8 unseen
  coins plus FTT.

0.40% fee per side, 8% stoploss, 24 h cooldown, like the paper bot. PSR = probabilistic
Sharpe ratio (deflated Sharpe with 1 trial, fair on fresh data) of the strategy's own returns:
it says the returns are positive, not that they beat buy & hold.

## Summary (glued test pieces, equal-weight basket)

| Data | B&H basket | sma50 rule | vote (paper bot) | voltarget | minhold (Vol strategy) | gated (trial 46) |
|---|---|---|---|---|---|---|
| A1: 6 trained coins, 2019-22 | +732.5% (DD 77%) | **+830.2%** (DD 61%, Sharpe 1.33) | +453.7% (DD 53%, Sharpe 1.18) | +254.9% | +282.7% | +85.1% |
| A2: 8 unseen coins, 2019-22 | **+573.3%** (DD 84%) | +530.6% (DD 68%) | +370.8% (DD 55%) | +221.8% | +213.8% | +75.2% |
| A3: dead coins LUNA + FTT | -49.4% (DD 99%) | **+1023.2%** | +760.7% | +671.4% | +625.2% | +526.0% |
| B: 8 unseen coins + FTT, 2024-26 | -49.5% (DD 75%) | -46.4% (DD 66%) | +17.0% (DD 41%) | +33.3% | +18.2% | **+55.1%** (DD 29%) |

Full tables (every piece, capture, sideways entries, PSR) are in the Deck's
`user_data/data/walk-forward/newdata.txt`; the key columns:

| Data | Variant | Sharpe/yr | Up-capture | Down-capture | Round trips | Sideways alpha/yr |
|---|---|---|---|---|---|---|
| A1 | vote | 1.18 | 51% | 24% | 247 | -2% |
| A1 | minhold | 1.04 | 39% | 24% | 221 | -15% |
| A1 | gated | 0.62 | 22% | 29% | 169 | -7% |
| A1 | sma50 | 1.33 | 65% | 26% | 294 | -3% |
| A2 | vote | 0.90 | 66% | 13% | 290 | -4% |
| A2 | minhold | 0.85 | 43% | 7% | 265 | +5% |
| B | vote | 0.35 | 77% | 45% | 265 | -24% |
| B | voltarget | 0.49 | 78% | 38% | 265 | -22% |
| B | minhold | 0.36 | 65% | 35% | 223 | -26% |
| B | gated | 0.72 | 72% | 24% | 148 | -10% |
| B | sma50 | -0.50 | 60% | 73% | 387 | -42% |

Dead coins, the crash pieces:

| Coin | Piece | B&H | vote | minhold | sma50 |
|---|---|---|---|---|---|
| LUNA | 2022-04 → 2022-08 (collapse) | -100.0% | -13.9% | -13.0% | -28.3% |
| FTT | 2022-08 → 2022-12 (FTX collapse) | -95.3% | -29.1% | -31.4% | -16.7% |

## What it means

- **The plain vote is a real crash filter, on data it never saw.** Re-evolved on 2018-2022
  data it beat buy & hold's Sharpe on the trained coins (1.18 vs 1.11), cut the worst drop
  from 77% to 53%, caught only 13-24% of the falls, and stepped out of LUNA (-14% vs -100%)
  and FTT (-29% vs -95%) before most of their collapse. On never-seen coins in 2024-26 it made
  +17% while they lost half.
- **In a bull market it lags buy & hold, and the 50-day rule beats it.** 2019-2022 was mostly
  up: the vote kept only about half of the rallies. The plain sma50 rule made more and had
  the better Sharpe there; in 2024-26 the same rule lost 46%. Neither wins everywhere; the
  vote is the steadier of the two across both periods.
- **The round 2-3 add-ons don't hold up in bull years.** Volatility-targeted stake and the
  7-day hold helped in 2024-26 (the data they were picked on, and again on unseen coins
  there), but in 2019-2022 they cut the vote's return by about 40% (Sharpe 1.04 vs 1.18): in
  a bull run the volatile trades are the big winners. They fit falling markets, not all
  markets.
- **Trial 46 (efficiency-ratio gate) fails its pre-registered bar.** It cut sideways entries
  everywhere and did best in 2024-26 (+55.1%, drawdown 29%), but in 2019-2022 its up-capture
  fell to 22-31% (bar: at least 60%) and its return to +75-85% (bar: at least the ungated
  one). Rejected, as pre-registered.
- **Sideways markets still cost money** in most variants, the same weak spot as before.

## Consequences

- Keep the running `neuroevo-slow` paper bot (the plain vote) as it is: it is the variant that
  held up best across both new data sets.
- `NeuroEvoSlowVolStrategy` (voltarget + minhold) is not better in general; it is a
  bear-market variant. It could run as a 7th paper bot next to the plain vote to watch the
  difference live, but only with Karl's go.
- The trend50 paper bot (50-day rule) stays an important benchmark: it beat the vote in
  2019-2022 and lost badly in 2024-26.

## Round 6: a 50/50 blend of the vote and the 50-day rule (research idea 39)

The vote and the 50-day rule fail in opposite markets, so: half the money in each, set back to
50/50 at the start of every month (`walk_forward.blend_table`, printed by both scripts; no new
trial, nothing chosen). Pass bar: the blend's worst 4-month piece AND its max drawdown better
than both alone.

| Data | Vote | sma50 | Blend 50/50 | B&H |
|---|---|---|---|---|
| 9 coins, 2024-26 (round 1) | +25.7%, DD 42.9%, worst -16.5% | +16.1%, DD 40.1%, worst -21.4% | +23.0%, **DD 35.9%**, worst -18.7% | -39.2% |
| 6 coins, 2019-22 | +453.7%, DD 52.9%, worst -18.3% | +830.2%, DD 61.1%, worst -23.7% | +654.5%, DD 57.0%, worst -20.8% | +732.5% |
| 8 unseen coins, 2019-22 | +370.8%, DD 55.4%, worst -23.3% | +530.6%, DD 68.2%, worst -30.8% | +479.4%, **DD 50.5%**, worst -26.7% | +573.3% |
| LUNA + FTT, 2020-22 | +760.7%, DD 63.0%, worst -29.1% | +1023.2%, DD 54.4%, worst -22.5% | +908.6%, DD 58.1%, worst -23.0% | -49.4% |
| 8 unseen coins + FTT, 2024-26 | +17.0%, DD 41.0%, worst -27.3% | -46.4%, DD 66.0%, worst -29.8% | -19.4%, DD 53.8%, worst -28.3% | -49.5% |

**Idea 39 fails its bar**: the blend lands between the two almost everywhere. It had the lowest
drawdown in two of five sets, but never the best worst piece. It is a smoother middle, not
better than both. Neither the vote nor the 50-day rule wins in every market; the paper trade
already runs both (`neuroevo-slow` and `trend50`), and the weekly report can show their
50/50 blend without a new bot.
