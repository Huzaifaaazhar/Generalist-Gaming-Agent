"""Rank an agent on the practice suite (and the sample games) through the real harness.

    python eval.py --agent agents/random_agent.py --suite suite_train --minutes 2 --seeds 1 --parallel 3
    python eval.py --compare evals/A.json evals/B.json

--suite: suite_train | suite_holdout | suite_edge | suite (all three) | sample (the 4 dataset games: unscored locally) |
a comma-separated list of game ids. Each (game, seed) runs `python -m gga.runner --game ...` in suite_root/
as its own process, so one crash never takes others down. Scores are the harness's own normalized best
(0..1, reference from suite/games_suite.json). Prints a table and writes evals/<stamp>_<agent>.json.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import os
import statistics as st
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent
ROOT = Path(os.environ.get("GGA_SUITE_ROOT", REPO / "suite_root"))
EVALS = Path(os.environ.get("GGA_EVALS", REPO / "evals"))
SAMPLE = ["asteroid_capitalist", "blarglike", "cavebots", "off_line"]


def select(suite: str) -> list[str]:
    if "+" in suite:   # union, e.g. suite+sample
        out = []
        for part in suite.split("+"):
            out += [g for g in select(part) if g not in out]
        return out
    games = json.loads((ROOT / "games.json").read_text())["games"]
    if suite == "sample":
        return SAMPLE
    if suite in ("suite_train", "suite_holdout", "suite_edge"):
        return sorted(g for g, r in games.items() if r.get("split") == suite)
    if suite == "suite":
        return sorted(g for g, r in games.items() if r.get("self_scored"))
    ids = suite.split(",")
    bad = [g for g in ids if g not in games]
    if bad:
        sys.exit(f"unknown games: {bad}")
    return ids


def run_one(agent: str, game: str, seed: int, minutes: float, out: Path, env: dict) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, "-m", "gga.runner", "--game", game, "--agent", agent, "--minutes", str(minutes),
           "--out", str(out), "--salt", f"eval{seed}"]
    t = time.time()
    p = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, text=True,
                       timeout=int(minutes * 60 + 900))
    (out / "runner.log").write_text(p.stdout + p.stderr)
    rec = {"game": game, "seed": seed, "rc": p.returncode, "wall_s": round(time.time() - t, 1)}
    ep = out / game / "episode.json"
    if not ep.exists():
        return {**rec, "status": "no episode.json", "score": 0.0, "error": (p.stdout + p.stderr)[-1500:]}
    e = json.loads(ep.read_text())
    steps = [json.loads(l) for l in (out / game / "steps.jsonl").read_text().splitlines() if l.strip()]
    lat = [s["wall_latency_s"] for s in steps if isinstance(s.get("wall_latency_s"), (int, float))]
    lag = [s["latency_frames"] for s in steps if isinstance(s.get("latency_frames"), (int, float))]
    # stuck: longest run of identical observation images, in seconds
    run_len, longest, prev = 0, 0, None
    for s in steps:
        h = s.get("obs_image_sha256")
        run_len = run_len + 1 if h and h == prev else 0
        longest, prev = max(longest, run_len), h
    rs, cs = e.get("render_stats") or {}, e.get("cadence_stats") or {}
    return {**rec, "status": e.get("status"), "score": e.get("score") if e.get("score") is not None else None,
            "raw_best": e.get("raw_best"), "steps": e.get("steps"), "speed": rs.get("speed"),
            "refused": cs.get("refused"), "notices": sum(1 for s in steps if s.get("notice")),
            "latency_median_s": round(st.median(lat), 3) if lat else None,
            "latency_p90_s": round(sorted(lat)[int(0.9 * len(lat))], 3) if lat else None,
            "lag_frames_median": st.median(lag) if lag else None,
            "frozen_longest_s": round(longest * 0.2, 1),
            "tools": {t: sum(1 for s in steps if s.get("tool") == t) for t in sorted({s.get("tool") for s in steps})},
            # the score the agent's planner read off the screen: a proxy where no reader exists (sample games)
            "read_score_max": max([(s.get("meta") or {}).get("rs") for s in steps
                                   if isinstance((s.get("meta") or {}).get("rs"), (int, float))], default=None),
            "modes": {m: sum(1 for s in steps if (s.get("meta") or {}).get("mode") == m) for m in ("plan", "fast")}}


def table(res: list[dict]) -> str:
    by = {}
    for r in res:
        by.setdefault(r["game"], []).append(r)
    lines = ["| game | score (mean over seeds) | raw best | status | latency median s | refused | frozen longest s | speed | read score |",
             "|---|---|---|---|---|---|---|---|---|"]
    for g, rs in sorted(by.items()):
        sc = [r["score"] for r in rs if r.get("score") is not None]
        lines.append(f"| {g} | {st.fmean(sc):.3f} | {[r.get('raw_best') for r in rs]} | "
                     f"{','.join(str(r.get('status')) for r in rs)} | {rs[0].get('latency_median_s')} | "
                     f"{sum(r.get('refused') or 0 for r in rs)} | {max(r.get('frozen_longest_s') or 0 for r in rs)} | "
                     f"{rs[0].get('speed')} | {[r.get('read_score_max') for r in rs]} |" if sc else
                     f"| {g} | n/a | {[r.get('raw_best') for r in rs]} | {','.join(str(r.get('status')) for r in rs)} | | | | | "
                     f"{[r.get('read_score_max') for r in rs]} |")
    return "\n".join(lines)


def mean_score(res: list[dict]) -> float | None:
    per = {}
    for r in res:
        if r.get("score") is not None:
            per.setdefault(r["game"], []).append(r["score"])
    return st.fmean(st.fmean(v) for v in per.values()) if per else None


def compare(a: Path, b: Path) -> None:
    A, B = json.loads(a.read_text()), json.loads(b.read_text())
    sa = {g: st.fmean(r["score"] for r in A["results"] if r["game"] == g and r.get("score") is not None)
          for g in {r["game"] for r in A["results"]} if any(r["game"] == g and r.get("score") is not None for r in A["results"])}
    sb = {g: st.fmean(r["score"] for r in B["results"] if r["game"] == g and r.get("score") is not None)
          for g in {r["game"] for r in B["results"]} if any(r["game"] == g and r.get("score") is not None for r in B["results"])}
    common = sorted(set(sa) & set(sb))
    print(f"| game | {A['agent']} | {B['agent']} | diff |\n|---|---|---|---|")
    for g in common:
        print(f"| {g} | {sa[g]:.3f} | {sb[g]:.3f} | {sb[g] - sa[g]:+.3f} |")
    d = [sb[g] - sa[g] for g in common]
    print(f"\nmean A {st.fmean(sa[g] for g in common):.3f}  mean B {st.fmean(sb[g] for g in common):.3f}  "
          f"diff {st.fmean(d):+.3f}  B better on {sum(x > 0 for x in d)}/{len(d)} games")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--agent")
    ap.add_argument("--suite", default="suite_train")
    ap.add_argument("--minutes", type=float, default=2.0)
    ap.add_argument("--seeds", type=int, default=1)
    ap.add_argument("--parallel", type=int, default=max(1, (os.cpu_count() or 2) // 2))
    ap.add_argument("--label")
    ap.add_argument("--compare", nargs=2, type=Path)
    args = ap.parse_args()
    if args.compare:
        return compare(*args.compare)
    if not ROOT.exists():
        sys.exit("suite_root/ missing: run python scripts/make_suite_root.py")
    agent = str(Path(args.agent).resolve()) if args.agent.endswith(".py") else args.agent
    label = args.label or Path(args.agent).stem
    stamp = time.strftime("%Y%m%d_%H%M%S")
    outdir = EVALS / f"{stamp}_{label}"
    env = dict(os.environ, GGA_HEADLESS=os.environ.get("GGA_HEADLESS", "1"))
    env.pop("GGA_SEED", None)   # each run gets --salt; the runner refuses a salt together with GGA_SEED
    env.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(ROOT / "kit" / "browsers"))
    jobs = [(g, s) for s in range(args.seeds) for g in select(args.suite)]
    print(f"{len(jobs)} episodes, {args.parallel} at a time, {args.minutes} min each -> {outdir}", flush=True)
    res = []
    with cf.ThreadPoolExecutor(args.parallel) as pool:
        futs = {pool.submit(run_one, agent, g, s, args.minutes, outdir / f"{g}_s{s}", env): (g, s) for g, s in jobs}
        for f in cf.as_completed(futs):
            g, s = futs[f]
            try:
                r = f.result()
            except Exception as e:
                r = {"game": g, "seed": s, "status": f"eval error {e!r}", "score": 0.0}
            res.append(r)
            print(f"  {g} s{s}: score={r.get('score')} raw={r.get('raw_best')} status={r.get('status')} "
                  f"wall={r.get('wall_s')}s", flush=True)
    summary = {"agent": label, "agent_path": agent, "suite": args.suite, "minutes": args.minutes,
               "seeds": args.seeds, "mean_score": mean_score(res), "results": sorted(res, key=lambda r: (r["game"], r["seed"]))}
    EVALS.mkdir(parents=True, exist_ok=True)
    out = EVALS / f"{stamp}_{label}.json"
    out.write_text(json.dumps(summary, indent=1))
    print("\n" + table(res))
    print(f"\nmean score over games: {summary['mean_score']}\nsaved {out}")


if __name__ == "__main__":
    main()
