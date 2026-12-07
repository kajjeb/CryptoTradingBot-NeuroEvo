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

Rule for new data: when data that was never used for any choice is added (older history,
coins never trained on), report the deflated Sharpe on that new data on its own as well.
