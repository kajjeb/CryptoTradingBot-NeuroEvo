# Step 2, round 2: slower decisions, cooldown, maker fee, seeds and voting

Run in the cloud on 2026-12-07, same 9-coin Binance history as [step2-results.md](step2-results.md).
Every row below is **5 evolutions** (seeds 42 to 46, 80 generations, 60 nets each), and the
"vote" columns are the 5 champions voting together (`neuro_engine.vote`: BUY or SELL only when
more than half agree, otherwise HOLD).

**Short answer: still no.** Slower decisions, a cooldown after a stoploss, the maker fee, a
harsher "worst third" score, 5 seeds and voting all leave the same picture: at any fee Kraken
charges you, the GA finds no skill, not even on the training years. Its best move is to (almost)
never trade. The fee sweep at the end shows why. The only signal the inputs carry is worth
**less than 0.05% per side**, which is 8 times smaller than Kraken's cheapest fee for you (0.40%).

## What's new in the code

| Option | What it does | Idea from |
|---|---|---|
| `--candle-hours 4` (or 12, 24) | Merges 1h candles into 4h (12h, daily). The inputs count in candles, so they all become 4× (12×, 24×) slower: "24 candles ago" becomes 4 days ago. | slower inputs, fewer trades |
| `--cooldown-hours 24` | No new buy for 24 h after a stoploss exit, like Freqtrade's StoplossGuard protection. Fixes the "stopped out 57 times but 99% in the market" problem. | research ideas 19, daily loss limit |
| `--combine worst` | Score = mean alpha of the worst third of all 90-day pieces of all coins, instead of mean − ½ spread. | research idea 1 (worst coin) |
| `--seeds 5` | 5 evolutions from different random starts; prints each seed's validate/test alpha. | research idea 4 |
| vote | The seeds' champions vote; saved as `vote_genomes` in the weights file, `report.py` uses them. | research idea 22 |

## Results

Alpha = timing skill per year, mean over the 9 coins (see `fitness.score`). "Best train score"
is the best of the 5 seeds on the training years: below 0 means the GA found nothing that beats
doing nothing, even on data it can see. Test period: 2026-02-18 → 2026-12-06, buy & hold basket −36%.

| Row | Candles | Fee / side | Cooldown | Score | Best train score | Vote: validate alpha | Vote: test alpha | Vote: test basket |
|---|---|---|---|---|---|---|---|---|
| a | 4h | 0.80% | – | spread | −0.022 | +0.03 | −0.00 | −0.4% |
| b | 4h | 0.80% | 24 h | spread | −0.026 | +0.01 | −0.04 | −3.2% |
| h | 4h | 0.80% | 24 h | worst | −0.037 | +0.00 | +0.00 | +0.0% (never trades) |
| c | 4h | 0.40% | 24 h | spread | −0.014 | +0.03 | −0.02 | −1.9% |
| d | 4h | 0.40% | 24 h | worst | −0.013 | +0.00 | +0.00 | +0.0% (never trades) |
| i | 4h | 0.40% | 72 h | spread | −0.015 | +0.00 | +0.00 | +0.0% (never trades) |
| f | 12h | 0.40% | 24 h | spread | −0.037 | −0.00 | +0.00 | +0.1% |
| e | daily | 0.40% | 24 h | spread | −0.000 | −0.35 | +0.03 | −22.4% |
| g | 1h | 0.40% | 24 h | spread | −0.011 | +0.00 | +0.00 | +0.0% (never trades) |

Single seeds tell the same story: of the 45 champions above, a few reach +0.05 to +0.14 test alpha,
but with a validation alpha of −0.3 or worse, so they could never have been picked honestly. That
is what luck looks like.

## Fee sweep: where is the breakeven?

Same setup as row c (4h, 24 h cooldown, 5 seeds, vote), evolved at lower fees:

| Fee / side evolved at | Best train score | Vote: validate alpha | Vote: test alpha | Vote: test basket |
|---|---|---|---|---|
| 0% | **+0.283** | **+0.54** (9 of 9 coins) | **+0.10** (6 of 9 coins) | −4.9% |
| 0.10% | −0.004 | +0.00 | +0.00 | +0.0% (never trades) |
| 0.20% | −0.010 | +0.00 | +0.00 | +0.0% (never trades) |

Then the zero-fee vote, re-scored at real fees (same trades, just charged more):

| Fee / side | Validate alpha | Test alpha | Test basket (B&H −36.4%) |
|---|---|---|---|
| 0% | +0.54 | +0.10 | −4.9% |
| 0.05% | +0.36 | −0.10 | −18.6% |
| 0.10% | +0.17 | −0.29 | −30.3% |
| 0.20% | −0.19 | −0.69 | −48.9% |
| 0.40% (Kraken maker) | −0.93 | −1.47 | −72.4% |

**This is the most useful finding of step 2.** With no fees, 5 voting nets on 4h candles do find
a timing signal that holds on all 9 coins in validation, and on 6 of 9 coins in the 2026 test
(+10% alpha a year). It even survives the test period, which the single-seed runs of round 1
never did. Voting helped: the vote's test alpha (+0.10) is better than the average seed (+0.02).

But the signal is small and needs about 160 round trips per coin in 10 months (one every 2 days).
At 0.05% per side it is already gone in the test period. Kraken's cheapest fee for your account is 0.40%.

## What this tells us

1. **The bottleneck is the fee, not the score or the GA.** The scoring now resists the known
   traps (sitting in cash, copying buy & hold, one lucky coin, one lucky seed). The inputs carry a
   weak short-term signal, much too weak to pay 0.4 to 0.8% per trade.
2. **To pay Kraken's fees, a net would need to catch moves of several percent and trade a few times
   a month at most.** The current 9 inputs (`features.py`) are short-term (momentum, RSI, distance
   to short moving averages). With daily candles, the GA still found nothing that validates.
3. **Volatility sizing** (stake smaller when the coin is wild) was **not** added: it changes how
   big a bet is, not whether the bet is good. It's worth adding once a net shows skill after fees.
4. The paper trade (step 3) is the right place to keep watching: the benchmarks don't depend on
   this, and the NeuroEvo bot there uses the step 1 weights.

## Ideas not tried yet

- **Different inputs, aimed at slow, large moves**: weekly trend, distance to the 50-day or
  200-day average, BTC's trend as an input for every coin, drawdown from the recent high.
  Changing the 9 inputs means changing `features.py` and the strategy; the 9-6-3 shape can stay.
- **Smoothed fitness** (score a genome by itself plus a few slightly mutated copies) and a
  ±10-20% weight-perturbation check, from the research report. Worth it once there is skill to protect.
- **Walk-forward** with expanding windows instead of one fixed split.
- **Slippage**: add ~0.1% per side on top of the fee once the fee breakeven is above 0.5%.

## Reproduce

```bash
python neuroevo/evolve.py user_data/data/binance --candle-hours 4 --cooldown-hours 24 --fee 0.004 --seeds 5   # row c
python neuroevo/evolve.py user_data/data/binance --candle-hours 4 --cooldown-hours 24 --fee 0 --seeds 5 --out /tmp/zero.json
python neuroevo/report.py user_data/data/binance --weights /tmp/zero.json --candle-hours 4 --cooldown-hours 24 --fee 0.004
```

Each 4h row takes about 2 minutes (5 seeds × 20 s), a 1h row about 10 minutes.
