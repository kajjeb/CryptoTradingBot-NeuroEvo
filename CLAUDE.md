# CLAUDE.md

A crypto paper-trading bot: a small neural network (9 inputs, 6 hidden, 3 outputs: BUY / HOLD / SELL)
evolved offline in `neuroevo/` and run by Freqtrade from `user_data/strategies/`.

Read `README.md` before starting: it holds the current status, folder layout and roadmap checklist.

## Commands

Run everything from the repository root, in a virtual environment (`.venv`).
Setup is in `doc/steam-deck-setup.md`; paper-trade commands are in `doc/step3-paper-trade.md`.

There is no test suite, linter or CI. Check a change with:

```bash
# Smoke test, no market data needed (needs numpy, pandas, pyarrow; numba makes it much faster)
python neuroevo/evolve.py --synthetic --generations 3 --out /tmp/smoke_weights.json
python -m compileall -q neuroevo scripts user_data/strategies
bash -n scripts/paper.sh
```

With candles in `user_data/data/binance` (not in Git):

- Inputs, network or strategy logic changed: `python neuroevo/lookahead_check.py user_data/data/binance`
  (looks for peeking at future prices).
- `fitness.py` or a strategy's trading rules changed: run Freqtrade's backtest and
  `neuroevo/compare_with_freqtrade.py` on the same dates (`doc/steam-deck-setup.md`, section 6).
  The two must agree.

Cloud sessions can't reach the exchanges, so candle downloads and Freqtrade backtests run on the
owner's own machine. Say which checks you could not run.

## Traps

- **`evolve.py` overwrites the live weights by default**, even with `--synthetic`: it writes
  `user_data/strategies/trader_weights.json` and `.h`. Pass `--out` unless replacing them is the goal.
- **The paper bots run from a checkout of this repo** on a home Linux PC. Do experiments in a separate
  Git worktree, and run the bots on that one computer only.
- Kraken's API returns only the last 720 candles. Long history comes from Binance, through the
  `config/history-binance.json` overlay.
- Freqtrade's `sample_strategy.py` is GPL-3 and this project stays MIT-compatible, so it is generated
  locally and ignored by Git. Check the license of any new library or copied code first.

## Trading rules to keep

- Long or flat only. A signal on candle t executes at t+1.
- The 8% stoploss is a hard limit the network can't override. `fitness.STOPLOSS` and the NeuroEvo
  strategies' `stoploss` must match.
- Results are charged Kraken's real fee per side: 0.80% for market orders, 0.40% for limit orders.
- Split by date: 60% train, 20% validate, 20% test. The test part is for the final report only;
  choose between ideas on validate.
- Before looking at the results of a new variant, add its line to `doc/trial-log.md`. The count
  corrects for luck, so it only goes up.
- Judge on data the evolution never saw, across several coins, against buy & hold.
- Keep the genome a flat list of 81 numbers in the order described at the top of `neuro_engine.py`.
  The ESP32 library (kajjeb/NeuroEvo) reads the same order through the exported `.h` file.
- Dry-run only. Real money waits for the owner's review of a long paper trade. Exchange API keys
  stay out of the repo and off the ESP32 boards.

## Code style

- Explain every abbreviation and jargon term in a comment where it is declared, and add new terms
  to `doc/glossary.md`.
- Comment the why, not the what. Keep files small and readable.
- Use standard code and official libraries, no hand-written assembly. Keep hardware access behind
  small interfaces.

## Branches and pull requests

- Branch names: `step<N>-<short-topic>`, or `misc-<topic>` for anything else. Not `claude/...`.
- The owner reviews every pull request.
- Every pull request updates `README.md`: tick what is done, add new sub-steps, note the PR number.
- This repo is public: no secrets or personal details in code, docs, commits or pull requests.
