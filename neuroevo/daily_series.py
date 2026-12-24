"""
daily_series.py - Turn a set of nets into one result per calendar day.

Used by evolve.py (to save every candidate's daily results) and champion_gate.py (to compare
two sets of weights on the same days).

Abbreviations used below:
    ret    = the day's return of an equal-weight basket of all coins (0.01 = +1%), after fees
    alpha  = the day's timing skill: the strategy's log return minus (time in market x the
             coin's log return), averaged over coins. Same idea as fitness.score()
    meta   = the extra information stored beside the weights in the .json file
    sha    = short fingerprint of a file's contents, to tell two weight files apart
"""
import hashlib
from pathlib import Path

import numpy as np
import pandas as pd

from fitness import STOPLOSS, backtest
import market_data  # noqa: F401  (puts the strategy folder on Python's search path)
from features_slow import SLOW_FEATURE_NAMES
from neuro_engine import load_weights, vote


def load_model(path: str) -> dict:
    """Everything needed to run saved weights the way they were evolved."""
    net, genome, meta = load_weights(path)
    genomes = [np.array(g) for g in meta.get("vote_genomes", [genome])]
    return {"act": lambda X: vote(net, genomes, X) if len(genomes) > 1 else net.act(genomes[0], X),
            "inputs": "slow" if meta.get("features") == SLOW_FEATURE_NAMES else "fast",
            "hours": int(meta.get("candle_hours", 1)),
            "cooldown": float(meta.get("cooldown_hours", 0.0)),
            "stoploss": float(meta.get("stoploss", STOPLOSS)),
            "data_end": meta.get("data_end"),
            "sha": hashlib.sha256(Path(path).read_bytes()).hexdigest()[:12]}


def daily_table(act, coins, fee: float, stoploss: float, cooldown_hours: float) -> pd.DataFrame:
    """One row per day with columns "ret" and "alpha". Every coin starts flat on its first
    candle of the window given. The basket is set back to equal weights every day."""
    rets, alphas = [], []
    for c in coins:
        if len(c.date) < 2:
            continue
        st = backtest(act(c.X), c.o, c.h, c.l, c.c, fee, stoploss, c.hours, cooldown_hours)
        day = pd.DatetimeIndex(c.date).floor("D")
        logs = pd.DataFrame({"strat": st["strat"], "market": st["market"]}, index=day).groupby(level=0).sum()
        rets.append(np.expm1(logs["strat"]).rename(c.name))
        alphas.append((logs["strat"] - st["time_in_market"] * logs["market"]).rename(c.name))
    # A coin that did not exist yet on some day is left out of that day's average.
    out = pd.DataFrame({"ret": pd.concat(rets, axis=1).mean(axis=1),
                        "alpha": pd.concat(alphas, axis=1).mean(axis=1)})
    out.index.name = "date"
    return out
