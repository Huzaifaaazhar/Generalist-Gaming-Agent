"""Summarize local harness runs (data/runs/*) into a markdown table.

python scripts/summarize_runs.py [run_dir ...]   # default: every run under data/runs
"""
import json
import statistics as st
import sys
from pathlib import Path

RUNS = Path(__file__).resolve().parent.parent / "data" / "runs"


def rows(run: Path):
    for ep in sorted(run.glob("*/episode.json")):
        e = json.loads(ep.read_text())
        rs, cs = e.get("render_stats") or {}, e.get("cadence_stats") or {}
        steps = [json.loads(l) for l in (ep.parent / "steps.jsonl").read_text().splitlines() if l.strip()]
        lat = [s["latency_frames"] for s in steps if s.get("latency_frames") is not None]
        hist = [s.get("history_frames", 0) for s in steps]
        yield {
            "run": run.name.split("_", 2)[-1], "game": e["game"], "status": e["status"], "steps": e["steps"],
            "game_s": rs.get("game_s"), "wall_s": rs.get("episode_wall_s"), "speed": rs.get("speed"),
            "load_s": rs.get("load_s"), "refused": cs.get("refused"), "replaced": cs.get("replaced"),
            "dropped": cs.get("dropped"), "reloads": cs.get("reloads"),
            "lag_frames_median": st.median(lat) if lat else None, "lag_frames_max": max(lat) if lat else None,
            "history_median": st.median(hist) if hist else None,
            "tools": dict(sorted({t: sum(1 for s in steps if s.get("tool") == t)
                                  for t in {s.get("tool") for s in steps}}.items())),
        }


def main():
    runs = [Path(p) for p in sys.argv[1:]] or sorted(p for p in RUNS.iterdir() if p.is_dir())
    cols = ["run", "game", "status", "steps", "game_s", "wall_s", "speed", "load_s", "refused", "replaced",
            "dropped", "lag_frames_median", "lag_frames_max", "history_median"]
    print("| " + " | ".join(cols) + " |")
    print("|" + "---|" * len(cols))
    for run in runs:
        for r in rows(run):
            print("| " + " | ".join(str(r[c]) for c in cols) + " |")


if __name__ == "__main__":
    main()
