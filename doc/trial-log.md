# Trial log (pre-registration)

Every configuration we try and look at the results of is a "trial". The more trials, the
more likely one of them looks good by pure luck, so the deflated Sharpe ratio (see
doc/glossary.md) needs the count. From 2026-12-07 on, every new variant gets a line here
**before** its results are looked at, and the count only goes up.

## Count before this log: about 40 (estimate)

Step 2 rounds 1 to 3 (doc/step2-results.md, step2-round2-results.md, step2-round3-results.md):
fitness variants, 1h / 4h / 12h / daily decisions, cooldowns, fees, "spread" vs "worst" scores,
fast vs slow inputs, and the fee-free evolution of the slow daily vote. Not all were written
down one by one, so 40 is a rounded-up estimate.

## Frozen procedure (the "slow daily vote")

Slow inputs (`features_slow.py`), daily decisions, 9-6-3 net, 15 seeds evolved at fee 0
with the "spread" score on 90-day pieces, champion per seed picked on the 4 months before the
test, majority vote, 0.40% fee per side in tests, 8% stoploss, 24 h cooldown after a stop.
Walk-forward: test pieces of 4 months from 2024-04-01, expanding training window
(`neuroevo/walk_forward.py`).

## New trials

| # | Date | What | Script | Result |
|---|---|---|---|---|
| 41 | 2026-12-07 | Walk-forward of the frozen procedure (and 3 simple trend rules as benchmarks, not candidates) | walk_forward.py | doc/step2-walk-forward-results.md |
| 42 | 2026-12-07 | Stake = share of the 15 nets that are in (each net trades 1/15) | stake_variants.py `fraction` | doc/step2-walk-forward-results.md |
| 43 | 2026-12-07 | Volatility-targeted stake, capped at the equal-weight stake | stake_variants.py `voltarget` | doc/step2-walk-forward-results.md |
| 44 | 2026-12-07 | Forced to cash while 30-day volatility > 80th percentile of the past year (80 fixed in advance) | stake_variants.py `volexit` | doc/step2-walk-forward-results.md |
| 45 | 2026-12-07 | Volatility-targeted stake + minimum hold of 7 days in and out (7 fixed in advance) | stake_variants.py `minhold` | doc/step2-walk-forward-results.md |
| 46 | 2026-12-07 | PRE-REGISTERED, not run yet: `minhold` + new entries only when the coin's 30-day Kaufman efficiency ratio is at least its own 1-year median (exits and stops unchanged; 30 days and median fixed). Judged ONLY on new data (archive 2018-2022 pieces, unseen coins), side by side with ungated `minhold`. Pass: fewer sideways entries, sideways alpha closer to 0, bull up-capture >= 60%, overall net >= ungated | new_data_test.py `gated` | FAILED on new data (doc/step2-new-data-results.md): bull up-capture 22-31%, return below ungated in 2019-22 |

Report-only checks (no choice made, no trial): random timing and market regimes,
`neuroevo/skill_checks.py`, 2026-12-07; random timing on unseen coins,
`neuroevo/random_timing_new_data.py` (round 10).

Rule for new data: when data that was never used for any choice is added (older history,
coins never trained on), report the deflated Sharpe on that new data on its own as well.
| 47 | 2026-12-07 | PRE-REGISTERED (Karl's idea, research idea 40): mixed vote of 3 voters with equal weight: the 15-net vote (as ONE voter, its own majority), the 50-day rule (close > 50-day average), a breakout rule (in at a close above the previous 50 days' highest close, out at a close below the previous 20 days' lowest); in when at least 2 of 3 say in. Same stop, cooldown, fee | new_data_test.py `mixed3` | FAILED: worst unseen piece -30.8% (2019-22) and -27.7% (2024-26) vs vote -23.3% / -27.3%; 2019-22 +963.9% passes |
| 48 | 2026-12-07 | PRE-REGISTERED: same voters, nets weight 1/2, each rule 1/4 (in when the weighted score > 1/2, out when < 1/2, otherwise keep) | new_data_test.py `mixedw` | FAILED: worst unseen piece -31.5% (2019-22) vs vote -23.3%; 2019-22 +679.3% passes |
| 49 | 2026-12-07 | PRE-REGISTERED (research idea 41): regime-switched mixed vote: while BTC's daily close is above its 200-day average use `mixed3` (2 of 3: nets, sma50, breakout), otherwise the 15-net vote alone. 200 days fixed. Same bar as 47-48 | new_data_test.py `regime` | FAILED: worst unseen piece 2024-26 -28.7% vs vote -27.3%; A1 +806.3% and A2 worst -21.7% pass; C +0.6%, B -23.8% |
| 50 | 2026-12-07 | PRE-REGISTERED (research idea 43): the plain vote, but after any exit (signal or stoploss) a coin may be bought again only on a day whose close is above the previous 20 days' highest close; first entries and exits unchanged. Bar: sideways alpha better than the vote in C and B; total return >= the vote's in at least 3 of the 5 sets; worst unseen piece (A2, B) no worse than the vote's; round trips down at least 20% | new_data_test.py `reentry20` | PASSED every part of its bar (doc/step2-new-data-results.md, round 8) |
| 51 | 2026-12-07 | PRE-REGISTERED (research idea 42, our design): a second net family on the same 9 inputs with every lookback x3 (returns 21/90 days, averages 150/400 days, slope over 30 days, drawdown 270 days, volatility 90 days, regime 270 days, BTC the same), evolved by the same frozen walk-forward recipe; 4th voter next to the 15-net vote, sma50 and breakout; in when at least 3 of 4 say in, out when at most 1, otherwise keep. Bar: sideways alpha better than the vote in C and B; worst unseen piece (A2, B) no worse than the vote's; A1 >= +642% | new_data_test.py `mixed4` | FAILED: sideways alpha B -27% vs -24%, worst B piece -28.0% vs -27.3%, A1 +610.9% < +642% |
| 52 | 2026-12-07 | PRE-REGISTERED (research, "nets or filter?"): the 50-day rule (close > 50-day average) with the same 20-day-high re-entry rule as trial 50. Counted as a trial because it could replace the nets. Read: if it matches `reentry20` on all 5 sets, the gain is the filter, not the nets | new_data_test.py `sma50re20` | NOT ADOPTED: the filter helps sma50 too (C +56.9% vs +16.1%, A1 +845% vs +830%) but on unseen coins 2024-26 it is -8.1% vs `reentry20` +47.3% (worst piece -17.0% vs -13.4%): the nets carry the bear years |
| 53 | 2026-12-07 | PRE-REGISTERED sensitivity of trial 50 (one trial, 20 stays the choice): re-entry lookbacks 10, 15, 30 and 50 days on the vote. Pass (plateau, not peak): every length beats the plain vote on sideways alpha in C and B | new_data_test.py `re10` `re15` `re30` `re50` | PASSED: sideways alpha C -17/-17/-18/-11% and B -13/-17/-16/-14% vs vote -21% / -24%; every length also beats the vote on return and worst piece in C and B. 20 is not a lucky peak. DSR at 53 trials: 13% (C+B) |
| 54 | 2026-12-07 | PRE-REGISTERED (research idea 44): same-exposure baseline: the plain vote with its stake cut, per coin and test piece, to `reentry20`'s time in market. Reading: if `reentry20` beats it on return in A2 and B and on worst piece in both, the filter removes the right exposure (chop days); if the scaled vote matches or beats it, `neuroevo-reentry` is just a smaller-stake vote | new_data_test.py `votescaled` | Scaled vote matches or beats it: A2 return +435.9% vs `reentry20` +309.1%, worst piece A2 -11.3% vs -18.0%, B -10.1% vs -13.4%; only B return favours `reentry20` (+47.3% vs +37.2%). `neuroevo-reentry` behaves mostly like a smaller-stake vote (round 11) |

Pre-registered bar for 47 and 48 (from the research thread, fixed before running): on unseen coins
the worst 4-month piece no worse than the plain vote; on the 6 coins in 2019-22 a return at least
halfway from the vote (+453.7%) to sma50 (+830.2%), i.e. >= +642%; also reported on 2024-26.

## Run on new data (2026-12-07)

`neuroevo/new_data_test.py` runs trials 41 (vote), 43 (voltarget), 45 (minhold) and the
pre-registered 46 (gated) unchanged on data from Binance's archive that no choice above saw:
2019-2022 re-evolved on the 6 coins that existed then, 8 never-trained coins, and the dead coins
LUNA and FTT. Its probabilistic Sharpe (1 trial) is fair for that data only.

Result: doc/step2-new-data-results.md.
