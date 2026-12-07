"""
paper_common.py - shared bits for paper_snapshot.py and paper_report.py.

Talks to each bot's local web API (Freqtrade's "REST API": plain web addresses that
answer with JSON, e.g. http://127.0.0.1:8091/api/v1/profit). Standard library only.

Abbreviations:
    API   = Application Programming Interface: here, the bot's web addresses for programs
    JSON  = JavaScript Object Notation, the text format the answers come in
    CSV   = Comma-Separated Values, a plain table file any spreadsheet opens
    UTC   = Coordinated Universal Time (Quebec is UTC-5 in winter, UTC-4 in summer)
"""
import base64
import json
import urllib.request
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
PAPER_DIR = PROJECT / "user_data" / "paper"
SNAPSHOTS = PAPER_DIR / "snapshots.csv"   # one row per bot per hour
COINS = PAPER_DIR / "coins.csv"           # one row per coin per hour (from the buyhold bot)
BOTS = ["neuroevo", "buyhold", "trend50", "breakout", "sample", "neuroevo-slow", "neuroevo-reentry"]
LABELS = {
    "neuroevo": "NeuroEvo (evolved net)",
    "buyhold": "Buy & hold basket (9 coins, 1/9 each)",
    "trend50": "Trend follower (50-day average)",
    "breakout": "Breakout vote (10-160 days)",
    "sample": "Freqtrade stock sample strategy",
    "neuroevo-slow": "NeuroEvo slow (daily vote of 15 nets)",
    "neuroevo-reentry": "NeuroEvo slow + re-entry on a 20-day high",
    "blend": "50/50 blend: basket + NeuroEvo",
}


def starting_money() -> float:
    """Fake dollars each bot starts with (dry_run_wallet in config/paper/common.json)."""
    cfg = json.loads((PROJECT / "config" / "paper" / "common.json").read_text())
    return float(cfg["dry_run_wallet"])


def bot_port(bot: str) -> int:
    cfg = json.loads((PROJECT / "config" / "paper" / f"{bot}.json").read_text())
    return cfg["api_server"]["listen_port"]


def api_get(bot: str, endpoint: str, timeout: float = 10):
    """GET /api/v1/<endpoint> from one bot, logging in with the password in api.json."""
    creds = json.loads((PAPER_DIR / "api.json").read_text())["api_server"]
    token = base64.b64encode(f"{creds['username']}:{creds['password']}".encode()).decode()
    req = urllib.request.Request(
        f"http://127.0.0.1:{bot_port(bot)}/api/v1/{endpoint}",
        headers={"Authorization": f"Basic {token}"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read())
