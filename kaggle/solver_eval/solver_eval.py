"""Kaggle run: score the public scripted solvers on the 4 released games, 10 minutes per game,
with the real harness and our score readers (Off Line, Asteroid Capitalist, Blarglike). Cavebots has
no reader: its survival per battle is read from the solver's own log (battle start -> results screen,
or the episode's end). Inputs: the competition data and the code dataset huzaifaazhar05/gga-agent-code.
Env knobs: SV_MINUTES (10), SV_SEEDS (2), SV_PAR (8), SV_AGENT (agents/solver_agent.py)."""
import glob, json, os, re, shutil, subprocess, sys, time
from pathlib import Path

INPUT, WORK = Path("/kaggle/input"), Path("/kaggle/working")
MIN, SEEDS, PAR = os.environ.get("SV_MINUTES", "10"), os.environ.get("SV_SEEDS", "2"), os.environ.get("SV_PAR", "8")
AGENT = os.environ.get("SV_AGENT", "agents/solver_agent.py")
LOG = open(WORK / "solver_eval.log", "a")


def log(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); LOG.write(s + "\n"); LOG.flush()


def sh(c):
    r = subprocess.run(c, shell=True, capture_output=True, text=True)
    return (r.stdout + r.stderr)[-4000:]


t0 = time.time()
data = next(INPUT.rglob("gga/protocol.py")).parents[1]
found = list(INPUT.rglob("scripts/make_suite_root.py"))
if not found:
    z = next(INPUT.rglob("code.zip"))
    sh(f"cd {WORK} && rm -rf code_unzip && mkdir code_unzip && cd code_unzip && unzip -q {z}")
    found = list((WORK / "code_unzip").rglob("scripts/make_suite_root.py"))
REPO = WORK / "repo"
shutil.rmtree(REPO, ignore_errors=True); shutil.copytree(found[0].parents[1], REPO)
log(sh(f"cp -r {data}/kit/browsers /tmp && chmod -R +x /tmp/browsers && dpkg -i {data}/kit/debs/*.deb >/dev/null 2>&1; "
       f"pip install -q --no-index --find-links {data}/kit/wheels playwright 2>&1 | tail -2"))
env = dict(os.environ, GGA_DATA=str(data), GGA_SUITE_ROOT=str(WORK / "suite_root"), GGA_EVALS=str(WORK / "evals"),
           PLAYWRIGHT_BROWSERS_PATH="/tmp/browsers", GGA_HEADLESS="1", SOLVER_LOG_DIR=str(WORK / "cavebots_logs"))
env.pop("GGA_SEED", None); os.environ.pop("GGA_SEED", None); os.environ.update(env)
log(sh(f"cd {REPO} && {sys.executable} scripts/make_suite_root.py"))
log("setup done", round(time.time() - t0), "s")
out = sh(f"cd {REPO} && {sys.executable} eval.py --agent {AGENT} --suite sample --minutes {MIN} --seeds {SEEDS} "
         f"--parallel {PAR} --label solvers")
log(out)
# Cavebots survival from each run's log: per battle, start -> results scene (defeat) or the episode's end.
end_t = float(MIN) * 60
for f in sorted(glob.glob(str(WORK / "cavebots_logs" / "*.log"))):
    best, start = 0.0, None
    for line in open(f):
        m = re.match(r"\s*([\d.]+) (.*)", line)
        if not m:
            continue
        t, msg = float(m.group(1)), m.group(2)
        if msg.startswith("battle ") and msg.endswith(" starts"):
            start = t
        elif msg == "scene results" and start is not None:
            best = max(best, t - start); start = None
    if start is not None:
        best = max(best, end_t - start)
    log(f"cavebots {Path(f).name}: best battle survived {best:.0f} s of {end_t:.0f} -> normalized {min(1.0, best / 600):.3f}")
sh(f"rm -rf {WORK}/repo {WORK}/suite_root {WORK}/code_unzip; cd {WORK}/evals && find . -name video -type d -prune -exec rm -rf {{}} +")
log("total", round(time.time() - t0), "s")
