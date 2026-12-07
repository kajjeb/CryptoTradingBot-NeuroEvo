"""
binance_archive.py - Download old and delisted 1h candles from Binance's public archive
(data.binance.vision) and save them as Freqtrade .feather files.

Why: every result so far uses the same 2022-12 → 2026-12 data, which we have looked at many
times. The only clean test left is data no choice was made on (doc/trial-log.md):
    older history  2017/2018 → 2022-11 for 6 of our coins: the 2018 bear, the 2020 crash,
                   the 2021 bull
    unseen coins   coins the nets never trained on, still trading
    dead coins     LUNA (Terra, collapsed May 2022) and FTT (FTX's token, collapsed Nov 2022)
Freqtrade's own download only reaches pairs Binance still lists, so dead coins need the
archive. Run it on the Deck (cloud sessions can't reach Binance), in the check worktree, NOT
in the folder the paper bots run from:

    cd /home/deck/dev/neuroevo-check
    python neuroevo/binance_archive.py --out user_data/data/binance-archive

It skips months already downloaded, so it can be re-run after an interruption.

Each monthly zip has a .CHECKSUM file next to it (SHA-256); a file that doesn't match is
refused. From 2025-01-01 on the archive gives times in microseconds instead of milliseconds;
both are handled.

Abbreviations used below:
    SHA-256  = a fingerprint of a file: if one byte changes, the fingerprint changes
    kline    = Binance's word for a candle
    ms / us  = milliseconds / microseconds since 1970-01-01 (Unix time)
    LUNA     = old Terra token. Binance later renamed it LUNC and gave the LUNA name to a NEW
               coin. The 2022-05 zip holds both: old LUNA until 2022-05-13 00:00, then nothing
               for 18 days, then the new coin at ~$9 from 2022-05-31. CUT_AFTER drops the new one
"""
import argparse
import hashlib
import io
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

import pandas as pd

BASE = "https://data.binance.vision/data/spot/monthly/klines/{s}/1h/{s}-1h-{m}.zip"
COLS = ["open_time", "open", "high", "low", "close", "volume", "close_time", "quote_volume",
        "trades", "taker_base", "taker_quote", "ignore"]

# Last candle to keep, where a file mixes two different coins under one name.
CUT_AFTER = {"LUNA": "2022-05-13 00:00"}

# coin: (first month, last month). Our 9 coins already have 2022-12 onward.
PLAN = {
    # older history of coins we train on (HBAR, SOL, AVAX were listed later: skipped)
    "BTC": ("2017-08", "2022-11"), "ETH": ("2017-08", "2022-11"), "BNB": ("2017-11", "2022-11"),
    "XRP": ("2018-05", "2022-11"), "ADA": ("2018-04", "2022-11"), "LINK": ("2019-01", "2022-11"),
    # unseen coins, still trading
    "LTC": ("2017-12", "2026-11"), "DOT": ("2020-08", "2026-11"), "ATOM": ("2019-04", "2026-11"),
    "DOGE": ("2019-07", "2026-11"), "TRX": ("2018-06", "2026-11"), "BCH": ("2019-11", "2026-11"),
    "XLM": ("2018-05", "2026-11"), "ETC": ("2018-06", "2026-11"),
    # dead coins
    "LUNA": ("2020-08", "2022-05"), "FTT": ("2019-07", "2026-11"),
}


def months(first: str, last: str) -> list[str]:
    return [p.strftime("%Y-%m") for p in pd.period_range(first, last, freq="M")]


def fetch(url: str) -> bytes | None:
    try:
        with urllib.request.urlopen(url, timeout=60) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None                     # month not in the archive (not listed yet / delisted)
        raise


def month_frame(symbol: str, month: str, cache: Path) -> pd.DataFrame | None:
    zpath = cache / f"{symbol}-1h-{month}.zip"
    if not zpath.exists():
        url = BASE.format(s=symbol, m=month)
        data = fetch(url)
        if data is None:
            return None
        check = fetch(url + ".CHECKSUM")
        if check is not None and check.split()[0].decode() != hashlib.sha256(data).hexdigest():
            raise ValueError(f"checksum mismatch for {url}")
        zpath.write_bytes(data)
    with zipfile.ZipFile(zpath) as z:
        raw = z.read(z.namelist()[0])
    df = pd.read_csv(io.BytesIO(raw), header=None, names=COLS)
    if not str(df.iloc[0, 0]).isdigit():   # some files have a header line
        df = pd.read_csv(io.BytesIO(raw))
        df.columns = COLS
    t = df["open_time"].astype("int64")
    unit = "us" if t.iloc[0] > 10**14 else "ms"
    return pd.DataFrame({"date": pd.to_datetime(t, unit=unit, utc=True),
                         **{k: df[k].astype(float) for k in ("open", "high", "low", "close", "volume")}})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="user_data/data/binance-archive")
    ap.add_argument("--coins", nargs="*", help="only these (default: the whole PLAN)")
    args = ap.parse_args()
    out = Path(args.out)
    cache = out / "zips"
    cache.mkdir(parents=True, exist_ok=True)
    for coin, (first, last) in PLAN.items():
        if args.coins and coin not in args.coins:
            continue
        symbol = f"{coin}USDT"
        parts = [f for m in months(first, last) if (f := month_frame(symbol, m, cache)) is not None]
        if not parts:
            print(f"{coin}: nothing in the archive")
            continue
        df = pd.concat(parts).drop_duplicates("date").sort_values("date").reset_index(drop=True)
        if coin in CUT_AFTER:
            df = df[df["date"] <= pd.Timestamp(CUT_AFTER[coin], tz="UTC")].reset_index(drop=True)
        df.to_feather(out / f"{coin}_USDT-1h.feather")
        print(f"{coin}: {len(df)} candles, {df['date'].iloc[0]:%Y-%m-%d} → "
              f"{df['date'].iloc[-1]:%Y-%m-%d}, last close {df['close'].iloc[-1]:g}")


if __name__ == "__main__":
    main()
