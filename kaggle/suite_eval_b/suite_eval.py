"""Kaggle GPU run: score agents on the practice suite (+ sample games) with the real harness.

Inputs: the competition data, the code dataset (huzaifaazhar05/gga-agent-code, built by
scripts/push_code_dataset.sh) and one VLM. Output: /kaggle/working/evals/*.json and suite_eval.log.
Env knobs: SE_MINUTES, SE_SUITE, SE_AGENTS (comma list of: random, fast, vlm), SE_PAR, SE_VLM_PAR.
"""
import json, os, shutil, subprocess, sys, time, urllib.request
from pathlib import Path

INPUT = Path("/kaggle/input")
WORK = Path("/kaggle/working")
MIN = os.environ.get("SE_MINUTES", "2")
SEEDS = os.environ.get("SE_SEEDS", "3")
SUITE = os.environ.get("SE_SUITE", "suite+off_line,asteroid_capitalist")
AGENTS = os.environ.get("SE_AGENTS", "fast").split(",")
PAR, VLM_PAR = os.environ.get("SE_PAR", "8"), os.environ.get("SE_VLM_PAR", "2")
LOG = open(WORK / "suite_eval.log", "a")


def log(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True)
    LOG.write(s + "\n"); LOG.flush()


def sh(c):
    r = subprocess.run(c, shell=True, capture_output=True, text=True)
    return (r.stdout + r.stderr)[-3000:]


t0 = time.time()
data = next(INPUT.rglob("gga/protocol.py")).parents[1]
found = list(INPUT.rglob("scripts/make_suite_root.py"))
if not found:  # dataset uploaded as a zip that was not unpacked
    z = next(INPUT.rglob("code.zip"))
    sh(f"cd {WORK} && rm -rf code_unzip && mkdir code_unzip && cd code_unzip && unzip -q {z}")
    found = list((WORK / "code_unzip").rglob("scripts/make_suite_root.py"))
code = found[0].parents[1]
log("data", data, "code", code)
REPO = WORK / "repo"
if REPO.exists():
    shutil.rmtree(REPO)
shutil.copytree(code, REPO)
log(sh(f"cp -r {data}/kit/browsers /tmp && chmod -R +x /tmp/browsers && dpkg -i {data}/kit/debs/*.deb >/dev/null 2>&1; "
       f"pip install -q --no-index --find-links {data}/kit/wheels playwright 2>&1 | tail -2"))
env = dict(os.environ, GGA_DATA=str(data), GGA_SUITE_ROOT=str(WORK / "suite_root"), GGA_EVALS=str(WORK / "evals"),
           PLAYWRIGHT_BROWSERS_PATH="/tmp/browsers", GGA_HEADLESS="1")
env.pop("GGA_SEED", None); os.environ.pop("GGA_SEED", None)   # eval.py passes --salt; the runner refuses both
os.environ.update(env)   # every later sh() and subprocess sees the suite root and browser paths
log(sh(f"cd {REPO} && GGA_DATA={data} GGA_SUITE_ROOT={WORK}/suite_root {sys.executable} scripts/make_suite_root.py"))
log("setup done", round(time.time() - t0), "s")

# ---- VLM server
cfgs = sorted(p.parent for p in INPUT.rglob("config.json") if "preprocessor_config.json" in os.listdir(p.parent)
              or any(n.startswith("tokenizer") for n in os.listdir(p.parent)))
log("model dirs", [str(c) for c in cfgs])
srv = None
if "vlm" in AGENTS and cfgs:
    sh(f"cat {cfgs[0]}/*.safetensors > /dev/null")
    srv = subprocess.Popen([sys.executable, str(REPO / "agent/vlm_server.py"), "--port", "8765", "--model", str(cfgs[0])],
                           stdout=open(WORK / "vlm_server.log", "w"), stderr=subprocess.STDOUT, env=env)
    for _ in range(600):
        try:
            log("vlm health", urllib.request.urlopen("http://127.0.0.1:8765/health", timeout=2).read().decode())
            break
        except Exception:
            if srv.poll() is not None:
                log("vlm server died:", (WORK / "vlm_server.log").read_text()[-2000:]); srv = None; break
            time.sleep(2)

runs = {"random": (REPO / "agents/random_agent.py", {}, PAR),
        "idle": (REPO / "agents/idle_agent.py", {}, PAR),
        "fast": (REPO / "agent/agent.py", {}, PAR),
        "vlm": (REPO / "agent/agent.py", {"GGA_VLM_URL": "http://127.0.0.1:8765"}, VLM_PAR)}
for name in AGENTS:
    if name == "vlm" and srv is None:
        log("skip vlm: no server"); continue
    path, extra, par = runs[name]
    t = time.time()
    out = sh(f"cd {REPO} && {sys.executable} eval.py --agent {path} --suite {SUITE} --minutes {MIN} --seeds {SEEDS} --parallel {par} --label {name}"
             if not extra else
             f"cd {REPO} && GGA_VLM_URL={extra['GGA_VLM_URL']} {sys.executable} eval.py --agent {path} --suite {SUITE} "
             f"--minutes {MIN} --seeds {SEEDS} --parallel {par} --label {name}")
    log(f"== {name} ({round(time.time() - t)} s)\n{out}")
    if name == "vlm":
        try:
            log("vlm stats", urllib.request.urlopen("http://127.0.0.1:8765/health", timeout=5).read().decode())
        except Exception as e:
            log("vlm stats error", e)
# keep the outputs small: drop per-step logs and frames, keep summaries + episode.json
sh(f"rm -rf {WORK}/repo {WORK}/suite_root {WORK}/code_unzip; cd {WORK}/evals && find . -name video -type d -prune -exec rm -rf {{}} +")
log("total", round(time.time() - t0), "s")
