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

## Round 7: a mixed vote of different kinds of voters (Karl's idea, trials 47-48)

Instead of 15 nets of the same kind, three different voters vote every day: the 15-net vote
(counted as ONE voter, so it can't outvote the rest), the 50-day rule, and a breakout rule (in
after a close above the previous 50 days' highest close, out after a close below the previous
20 days' lowest). `mixed3` = one vote each, in when 2 of 3 say in. `mixedw` = nets 1/2, each
rule 1/4. Both, and their pass bar, were written in [trial-log.md](trial-log.md) before the
run. Same 0.40% fee, 8% stop, 24 h cooldown, all-or-nothing stake. Part C re-runs our 9 coins
in 2024-26 with the same code (the vote comes out at +25.7% again, so it matches round 1;
`minhold` differs a little from round 2 because the volatility target here sees the longer
archive history).

Not included: nets on other inputs or timeframes. The fast 1h and 4h nets showed no skill
after fees in round 2, so they would add a noisy voter, and they would need new evolutions.

| Data | Vote | sma50 | mixed3 | mixedw | B&H |
|---|---|---|---|---|---|
| A1: 6 coins, 2019-22 | +453.7%, worst -18.3% | +830.2%, worst -23.7% | **+963.9%**, Sharpe 1.42, worst -22.2% | +679.3%, worst -22.8% | +732.5% |
| A2: 8 unseen coins, 2019-22 | +370.8%, worst -23.3% | **+530.6%**, worst -30.8% | +385.7%, worst -30.8% | +221.5%, worst -31.5% | +573.3% |
| A3: LUNA + FTT | +760.7% | **+1023.2%** | +896.3%, worst -20.2% | +882.5% | -49.4% |
| C: our 9 coins, 2024-26 | **+25.7%**, DD 42.9% | +16.1% | +3.8% | +23.9%, **DD 36.4%** | -39.2% |
| B: 8 unseen coins + FTT, 2024-26 | **+17.0%**, worst -27.3% | -46.4% | -19.4%, worst -27.7% | +14.7%, **worst -23.0%** | -49.5% |

**Both fail the pre-registered bar.** The 2019-22 return bar (at least +642%) is met by both
(mixed3 +963.9%, the best of everything there; mixedw +679.3%), but the worst piece on unseen
coins is worse than the plain vote's in 2019-22 for both (-30.8% and -31.5% vs -23.3%), and
mixed3 also in 2024-26.

What it shows: with equal votes the two rules outvote the nets, so `mixed3` behaves like a
better 50-day rule: excellent in the 2019-22 bull, poor in the 2024-26 falls (+3.8% and -19.4%
where the plain vote made +25.7% and +17.0%). Giving the nets half the weight (`mixedw`)
lands between the vote and the rules almost everywhere, like the money blend of round 6. No
mix beats the plain vote in every market; the plain vote remains the steadiest across all
five data sets.

## Round 8: three more ways to fix the sideways weak spot (trials 49-51)

All three pre-registered in [trial-log.md](trial-log.md) with their bars before the run; same
five data sets (A1 6 coins 2019-22, A2 8 unseen coins 2019-22, A3 LUNA + FTT, C our 9 coins
2024-26, B 8 unseen coins + FTT 2024-26).

- `regime` (trial 49, research idea 41): the mixed vote while Bitcoin is above its 200-day
  average, the nets alone otherwise. **Fails**: worst unseen piece in 2024-26 -28.7% vs the
  vote's -27.3%; C +0.6%, B -23.8%.
- `reentry20` (trial 50, research idea 43): the plain vote, but after any exit a coin is
  bought again only on a close above its previous 20-day high. **Passes every part of its bar.**
- `mixed4` (trial 51): a 4th voter, a second 15-net family evolved on the same inputs with
  every lookback x3. It disagrees with the daily nets on 64-71% of sideways days, so it is a
  genuinely different voter, but **fails**: sideways alpha in B -27% vs -24%, worst B piece
  -28.0% vs -27.3%, A1 +610.9% (bar +642%).

| Data | Vote | reentry20 | Change |
|---|---|---|---|
| A1: 6 coins, 2019-22 | +453.7%, DD 52.9%, worst -18.3%, 247 trips | **+605.8%**, DD **42.8%**, worst **-15.5%**, 169 trips | Sharpe 1.18 → 1.41 |
| A2: 8 unseen coins, 2019-22 | +370.8%, DD 55.4%, worst -23.3%, 290 trips | +309.1%, DD **38.1%**, worst **-18.0%**, 204 trips | Sharpe 0.90 → 0.84 |
| A3: LUNA + FTT | +760.7%, DD 63.0%, 51 trips | +474.3%, DD 60.4%, 37 trips | Sharpe 1.76 → 1.55 |
| C: our 9 coins, 2024-26 | +25.7%, DD 42.9%, worst -16.5%, 269 trips | **+56.0%**, DD **23.9%**, worst **-10.7%**, 156 trips | Sharpe 0.43 → 0.77 |
| B: 8 unseen coins + FTT, 2024-26 | +17.0%, DD 41.0%, worst -27.3%, 265 trips | **+47.3%**, DD **26.1%**, worst **-13.4%**, 151 trips | Sharpe 0.35 → 0.64 |

Bar check for `reentry20`: sideways alpha better in C (-13% vs -21%) and B (-14% vs -24%);
return above the vote in 3 of 5 sets (A1, C, B); worst unseen piece better in A2 and B; round
trips down 27-42% everywhere. Its max drawdown is lower than the vote's in all five sets.

What it means: the sideways losses really were whipsaws, selling and buying back inside a
range, and one fixed rule that only allows a re-buy on a new 20-day high removes most of them
without touching the first entry or any exit. It costs some return in the strongest bull runs
(A2, A3) and gives a much smoother ride everywhere. It is the first change that held up on all
five data sets. It is still one of 51 trials, so the paper trade has to confirm it:
`NeuroEvoSlowReentryStrategy.py` implements it for Freqtrade (not checked on the Deck yet, not a
paper bot).

### Random-timing check of `reentry20` (report-only, our 9 coins 2024-26)

`python neuroevo/skill_checks.py user_data/data/binance --cache wf.json --variant reentry20`
(same trades on random dates, 1,000 per piece, daily-close pricing, full stake):

| Strategy | Real (glued) | Median random | Real beats | Pieces where real beats >= 80% |
|---|---|---|---|---|
| plain vote | +35.4% | +19.7% | 74% | - |
| minhold (round 4) | +52.0% | +29.9% | 84% | 2 of 8 |
| **reentry20** | **+60.7%** | +17.3% | **97%** | 3 of 8 |

The re-entry rule is the first variant whose timing beats 95% of the random versions over the
whole record (round 4's bar), so its gain is timing, not just less time in the market. It
still beats 80% of them in only 3 of the 8 pieces. By regime it cuts the sideways loss from
-20% to -13% a year and the bear-day loss from -19% to -3%, with fewer entries (89 vs 163 in
sideways days).

## Round 9 (trials 52-53): nets or filter? plateau or peak? deflated Sharpe

Run: `python neuroevo/new_data_test.py ... --round9` (same caches, nothing re-evolved).

| Set | B&H | vote | sma50 | reentry20 | sma50re20 | re10 | re15 | re30 | re50 |
|---|---|---|---|---|---|---|---|---|---|
| A1 6 trained coins 2019-22 | +732.5% | +453.7% | +830.2% | +605.8% | +845.4% | +630.8% | +603.4% | +672.7% | +677.1% |
| A2 8 unseen coins 2019-22 | +573.3% | +370.8% | +530.6% | +309.1% | +496.5% | +450.8% | +333.1% | +297.6% | +290.2% |
| A3 LUNA + FTT | -49.4% | +760.7% | +1023.2% | +474.3% | +589.8% | +704.3% | +671.2% | +563.2% | +604.8% |
| C our 9 coins 2024-26 | -39.2% | +25.7% | +16.1% | +56.0% | +56.9% | +56.8% | +47.6% | +39.4% | +33.8% |
| B unseen + FTT 2024-26 | -49.5% | +17.0% | -46.4% | +47.3% | -8.1% | +50.9% | +48.1% | +39.9% | +34.6% |

- **Nets or filter (trial 52):** both. The 20-day-high re-entry rule also lifts sma50 (C +16% to
  +57%, B -46% to -8%), so the filter is a real part of the gain. But on unseen coins in the
  2024-26 bear the net version is +47% and the sma50 version -8%: the nets are what keep it out
  of falling coins. sma50 + filter is better in the 2019-22 bull, as sma50 always is. Not adopted.
- **Plateau (trial 53):** every lookback 10-50 days beats the plain vote on sideways alpha in C
  and B (C -17/-17/-18/-11% and B -13/-17/-16/-14% vs -21% / -24%), and on return and worst piece.
  Longer lookbacks trade less, lose less in the worst piece and give up more of the rebounds.
  20 sits in the middle of a plateau, not on a peak.
- **Deflated Sharpe at 53 trials** (C and B baskets averaged day by day): reentry20 13%
  (vote 5%, sma50 1%); without a luck penalty (PSR) 90%. Better than anything before, still far
  from the 95% that would prove timing skill: 2.7 years of daily data cannot separate this from
  luck after 53 tries. It is a better risk filter, not proven skill.
- **Cost (A3):** re-entry only after a new high gives up the first leg of every rebound, which is
  why it trails the plain vote on LUNA/FTT's 2021 run (+474% vs +761%) while still avoiding both
  collapses.

## Freqtrade check of NeuroEvoSlowReentryStrategy (Deck, 2026-12-07)

Binance history, 1d, fee 0.4%, `--enable-protections`, 9 coins, commit f5d2d12.

| Period | Market | Re-entry | Plain vote | Trades (re / plain) | Stoploss exits (re / plain) | Wallet drawdown (re / plain) |
|---|---|---|---|---|---|---|
| Test 2026-02-15 → 2026-12-06 | -35.5% | +17.3% | +13.2% | 31 / 45 | 4 / 9 | 12.9% / 16.6% |
| Validate 2025-04-28 → 2026-02-15 | -33.4% | -1.2% | -12.5% | 42 / 66 | 17 / 25 | 23.8% / 28.8% |

Every re-entry (22 in test, 33 in validate) had a signal-day close above the previous 20 days'
highest close; none broke the rule. About 130 coin-days per period had a BUY signal refused by
the rule. `compare_with_freqtrade.py` has no re-entry option yet, so fitness.py was not compared
trade for trade here.

## Round 10: random timing on coins it never trained on (report-only, not a trial)

`neuroevo/random_timing_new_data.py` runs the random-timing check of `skill_checks.py` (same
trades, same lengths, 1,000 copies on random dates) on data no choice was made on. Simple pricing
(close to close, stops at the close), as in `skill_checks.py`, so the real returns differ a little
from the tables above.

| Set | vote: real vs random median | vote beats | reentry20: real vs random median | reentry20 beats |
|---|---|---|---|---|
| C our 9 coins 2024-26 (round 8) | +35.4% vs +19.7% | 74% | +60.7% vs +17.3% | 97% |
| A2 8 unseen coins 2019-22 | +449.5% vs +296.5% | 79% | +349.6% vs +331.8% | 53% |
| B 8 unseen coins + FTT 2024-26 | +17.3% vs +25.4% | 37% | +54.8% vs +33.3% | 79% |

The 97% on our own coins does not hold on unseen coins: 53% and 79%, no better than chance at
the usual 95% bar. So the re-entry rule's gain is mostly fewer trades and less time in choppy
markets, not proven timing. That matches the deflated Sharpe (13% at 53 trials). It is still the
best risk filter we have (lower drawdown and fewer round trips on every set), which is what the
7th paper bot will test with live prices.

## Round 11 (trial 54): is the re-entry rule more than a smaller stake?

`votescaled` = the plain vote, same trades, with its stake cut per coin and test piece to
`reentry20`'s time in market (so both are invested the same share of the time). It uses
`reentry20`'s exposure, which is only known afterwards, so it is a yardstick, not a strategy.
Run: `python neuroevo/new_data_test.py ... --round11 --trials 54`.

| Set | B&H | vote | reentry20 | votescaled | Worst piece: reentry20 / votescaled | Max drop: reentry20 / votescaled |
|---|---|---|---|---|---|---|
| A1 6 trained coins 2019-22 | +732.5% | +453.7% | +605.8% | +614.6% | -15.5% / -13.5% | 42.8% / 39.3% |
| A2 8 unseen coins 2019-22 | +573.3% | +370.8% | +309.1% | +435.9% | -18.0% / -11.3% | 38.1% / 33.6% |
| A3 LUNA + FTT | -49.4% | +760.7% | +474.3% | +889.4% | -24.0% / -18.8% | 60.4% / 49.5% |
| C our 9 coins 2024-26 | -39.2% | +25.7% | +56.0% | +28.3% | -10.7% / -10.2% | 23.9% / 23.5% |
| B unseen + FTT 2024-26 | -49.5% | +17.0% | +47.3% | +37.2% | -13.4% / -10.1% | 26.1% / 21.4% |

Pre-registered reading: `reentry20` had to beat the scaled vote on return in A2 and B and on
worst piece in both. It wins only B's return. The scaled vote has the smaller worst piece and max
drop on every set, and the higher return on 3 of 5. So most of what the re-entry rule gives is
what a smaller stake gives: less time exposed. Its one real extra is fewer round trips (fewer fees)
and the 2024-26 bear years, where it did better. Deflated Sharpe at 54 trials: `reentry20` 13%,
`votescaled` 9%.

What this means for the paper bots: `neuroevo-reentry` should be read as "the vote, less exposed".
If it beats `neuroevo-slow` in the coming weeks, that is expected from lower exposure in a falling
market and is not by itself evidence for the rule.
