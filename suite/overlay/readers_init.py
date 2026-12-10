"""Score readers for the local practice suite (replaces the withheld package in our suite root only).

Suite games define globalThis.__ggaGroundTruthRead themselves, so their Reader has no hooks: the harness
only installs its observer (gga/state.py OBSERVER_JS), which keeps the best value over the episode.
"""
import json
from pathlib import Path

from ..state import Reader

_GAMES = json.loads((Path(__file__).resolve().parents[2] / "games.json").read_text())["games"]
READERS: dict = {gid: Reader(game=gid, hooks=(), note="self-scored practice game",
                        aggregation="min" if (row.get("scoring") or {}).get("direction") == "minimize" else "max")
                 for gid, row in _GAMES.items() if row.get("self_scored")}
