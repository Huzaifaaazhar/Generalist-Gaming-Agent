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

# Our own readers for two of the four sample games, so they can be scored locally (the organizers' readers are
# withheld). Each hook exposes the game's own score variable; the harness keeps the best value over the episode.
from ..state import Hook, reader_js  # noqa: E402

READERS["off_line"] = Reader(
    game="off_line", note="our reader: score shown on screen = floor(score / 10)",
    hooks=(Hook(path="Racing/off-line/web_build/src/js/script.js",
                sha256="9a5bdb2ef5087c8f4d6561299d996147952642ac4634053018e41733282cce30",
                append=reader_js("return {state:'playing', value: Math.floor((typeof score==='number'?score:0)/10)};")),))
READERS["asteroid_capitalist"] = Reader(
    game="asteroid_capitalist", note="our reader: dollars from kills (the game's x.score)",
    hooks=(Hook(path="Action/asteroid-capitalist/web_build/dist/app.js",
                sha256="9e2953a511d63e12c5d0171b58750d8dce6f6f8660d184d558fbcfb80057fefb",
                replace=(("x.score+=t,o.text=", "x.score+=t,globalThis.__ggaDollars=x.score,o.text="),),
                append=reader_js("return {state:'playing', value: Number(globalThis.__ggaDollars)||0};")),))
READERS["blarglike"] = Reader(
    game="blarglike", note="our reader: floor number x nutrients gathered (the game's global.gmlplayer_floor, _nutrients)",
    hooks=(Hook(path="Adventure/blarglike/web_build/html5game/Blarglike.js",
                sha256="99b7a2a6ed3fca7d63fd2b5b0fc235f1ffc8fa9362e118f80bc230706bd15a17",
                append=reader_js("var g = (typeof global !== 'undefined') ? global : null;"
                                 " var f = g ? Number(g.gmlplayer_floor) : NaN, n = g ? Number(g.gmlplayer_nutrients) : NaN;"
                                 " if (!isFinite(f) || !isFinite(n)) return {state:'loading'};"
                                 " return {state:'playing', value: f * n};")),))
