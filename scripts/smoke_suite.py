"""Smoke-test practice games through the real harness: each must load, reach 'playing' after a
generic opener, and report a numeric score through the reader.

    python scripts/smoke_suite.py [game_id ...]      # default: every self-scored game
Run from anywhere; uses suite_root/ (build it with scripts/make_suite_root.py).
"""
import json
import os
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "suite_root"
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

from gga.game import Game  # noqa: E402

KEYS = ["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown", "Space", "w", "a", "s", "d", "j", "k"]


def opener(w, h):
    return [("press_key", {"key": "Enter"}), ("press_key", {"key": "Space"}),
            ("click", {"x": w // 2, "y": int(h * 0.63)}), ("click", {"x": w // 2, "y": h // 2}),
            ("press_key", {"key": "ArrowRight"})]


def smoke(gid, seconds=20):
    rng = random.Random(0)
    game = Game(gid)
    game.initialize({"minutes": seconds / 60})
    w, h = game.spec.viewport
    states, scores, n = set(), [], 0
    plan = opener(w, h)
    while not game.is_terminal():
        obs = game.get_observation()
        if n < len(plan):
            tool, params = plan[n]
        else:
            r = rng.random()
            if r < 0.4:
                tool, params = "click", {"x": rng.randrange(w), "y": rng.randrange(h)}
            elif r < 0.8:
                tool, params = "press_key", {"key": rng.choice(KEYS)}
            else:
                tool, params = "skip", {}
        game.handle_tool(tool, params)
        n += 1
        if n % 5 == 0:
            sc = game.get_score()
            scores.append(sc)
            if game.reading:
                states.add(game.reading.get("state"))
    best = game.best_value
    game.stop()
    ok = "playing" in states or "terminal" in states
    return {"game": gid, "ok": ok, "states": sorted(s for s in states if s), "best_raw": best,
            "last_norm": scores[-1] if scores else None, "steps": n}


def main():
    games = json.loads((ROOT / "games.json").read_text())["games"]
    ids = sys.argv[1:] or [g for g, r in games.items() if r.get("self_scored")]
    out = []
    for gid in ids:
        t = time.time()
        try:
            r = smoke(gid)
        except Exception as e:
            r = {"game": gid, "ok": False, "error": repr(e)[:300]}
        r["wall_s"] = round(time.time() - t, 1)
        out.append(r)
        print(json.dumps(r), flush=True)
    bad = [r["game"] for r in out if not r["ok"]]
    print("FAILED:" if bad else "ALL OK", " ".join(bad))


if __name__ == "__main__":
    main()
