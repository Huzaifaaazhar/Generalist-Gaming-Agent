"""Build notebooks/phase0_recon.ipynb, the Phase 0 recon notebook run on Kaggle.

Run: python scripts/build_phase0_notebook.py
"""
import os

import nbformat as nbf

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "notebooks", "phase0_recon.ipynb")

cells = []


def md(s):
    cells.append(nbf.v4.new_markdown_cell(s.strip("\n")))


def code(s):
    cells.append(nbf.v4.new_code_cell(s.strip("\n")))


md(r"""
# Phase 0 recon: Generalist Gaming Agent

Reads the harness, runs baseline agents on the sample games and times open VLMs on this GPU.
Everything lands in `/kaggle/working/phase0_report.zip`.

**Settings before Run All** (right-hand panel):
1. **Input**: Add Input, then the competition *Generalist Gaming Agent* (accept the rules first).
2. **Accelerator**: the largest GPU offered (RTX Pro 6000 if listed, else GPU T4 x2 or P100).
3. **Internet**: On. Needed for `pip` and model downloads (needs a phone-verified Kaggle account).
   This is a development run, not a submission.

Run All takes about 30–60 minutes. Then download `phase0_report.zip` from the Output panel.
Part 5 (VLM latency) is the slow part; set `RUN_VLM = False` in the next cell to skip it.
""")

code(r"""
RUN_BASELINES = True      # Part 4: stub / random / slow agents on every sample game
RUN_VLM = True            # Part 5: VLM latency (needs GPU + Internet)
BASELINE_MINUTES = 1
VLM_CANDIDATES = [        # tried in order; failures are recorded and skipped
    "HuggingFaceTB/SmolVLM2-2.2B-Instruct",
    "Qwen/Qwen2.5-VL-3B-Instruct",
    "Qwen/Qwen3-VL-4B-Instruct",
    "Qwen/Qwen2.5-VL-7B-Instruct",
    "Qwen/Qwen3-VL-8B-Instruct",
]
""")

md("## Part 1: setup and environment")

code(r"""
import glob, json, os, platform, shutil, subprocess, sys, textwrap, time, traceback
from pathlib import Path

OUT = Path("/kaggle/working/phase0")
shutil.rmtree(OUT, ignore_errors=True)
(OUT / "sources").mkdir(parents=True)
(OUT / "logs").mkdir()
(OUT / "frames").mkdir()
REPORT = OUT / "report.md"
REPORT.write_text("# Phase 0 report\n\n")

def rep(title, body=""):
    with open(REPORT, "a") as f:
        f.write(f"## {title}\n\n{body}\n\n")
    print(f"== {title}\n{body[:4000]}\n")

def run(cmd, timeout=600, cwd=None, env=None):
    t0 = time.time()
    try:
        p = subprocess.run(cmd, shell=True, capture_output=True, text=True,
                           timeout=timeout, cwd=cwd, env=env)
        out, rc = (p.stdout or "") + (p.stderr or ""), p.returncode
    except subprocess.TimeoutExpired as e:
        out = ((e.stdout or b"").decode(errors="replace") if isinstance(e.stdout, bytes) else (e.stdout or ""))
        out += "\n[TIMEOUT]"
        rc = "timeout"
    return rc, out, round(time.time() - t0, 1)

def block(s, n=6000):
    s = s if len(s) <= n else s[:n // 2] + "\n...[cut]...\n" + s[-n // 2:]
    return "```\n" + s + "\n```"

lines = []
for label, cmd in [
    ("GPU", "nvidia-smi"),
    ("Python", "python --version"),
    ("OS", "cat /etc/os-release | head -3; uname -r"),
    ("CPU / RAM", "nproc; free -g"),
    ("Disk", "df -h /kaggle/working /tmp"),
    ("CUDA toolkit", "nvcc --version | tail -2"),
    ("Key packages", "pip list 2>/dev/null | grep -i -E '^(torch|transformers|accelerate|vllm|playwright|pillow|bitsandbytes|compressed|flash|xformers|numpy) '"),
]:
    rc, out, _ = run(cmd, timeout=60)
    lines.append(f"### {label}\n{block(out)}")
try:
    import torch
    lines.append(f"torch {torch.__version__}, cuda {torch.version.cuda}, available {torch.cuda.is_available()}, "
                 f"devices {[torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())]}")
except Exception as e:
    lines.append(f"torch import failed: {e!r}")
rep("Environment", "\n\n".join(lines))
""")

md("## Part 2: locate the data and copy the harness source")

code(r"""
hits = glob.glob("/kaggle/input/**/gga/protocol.py", recursive=True)
assert hits, "Competition data not found: add it with Add Input (see the first cell)."
ROOT = Path(hits[0]).parent.parent
print("ROOT =", ROOT)

def tree(p, depth=3, max_per_dir=40):
    out = []
    def walk(d, lvl):
        try:
            ents = sorted(d.iterdir())
        except Exception as e:
            out.append("  " * lvl + f"[{e}]"); return
        for i, e in enumerate(ents):
            if i >= max_per_dir:
                out.append("  " * lvl + f"... {len(ents) - max_per_dir} more"); break
            if e.is_dir():
                sz = sum(f.stat().st_size for f in e.rglob("*") if f.is_file())
                out.append("  " * lvl + f"{e.name}/  ({sz/1e6:.1f} MB)")
                if lvl + 1 < depth:
                    walk(e, lvl + 1)
            else:
                out.append("  " * lvl + f"{e.name}  ({e.stat().st_size/1e3:.1f} KB)")
    walk(p, 0)
    return "\n".join(out)

rep("Dataset tree", f"Root: `{ROOT}`\n\n" + block(tree(ROOT, depth=4), 20000))

TEXT_EXT = {".py", ".md", ".txt", ".json", ".toml", ".cfg", ".yaml", ".yml", ".ini", ".sh", ".html", ".js", ".css"}
copied, skipped = [], []
for f in ROOT.rglob("*"):
    if not f.is_file():
        continue
    rel = f.relative_to(ROOT)
    top = rel.parts[0]
    if top == "kit":
        continue  # wheels and browser binaries; listed in the tree only
    if f.suffix.lower() in TEXT_EXT and f.stat().st_size <= 2_000_000:
        dst = OUT / "sources" / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(f, dst)
        copied.append(str(rel))
    else:
        skipped.append(f"{rel} ({f.stat().st_size/1e3:.0f} KB)")
rep("Copied source files", f"{len(copied)} copied into sources/, {len(skipped)} binary or large files skipped.\n\n"
    + block("\n".join(sorted(skipped)[:300]), 15000))

rc, out, _ = run(f"ls -la {ROOT}/kit; find {ROOT}/kit -maxdepth 2 | head -100", timeout=60)
rep("kit/ contents", block(out))
""")

md("## Part 3: install Playwright (kit first, then pip)")

code(r"""
KIT = ROOT / "kit"
attempts = []
rc, out, t = run(f"pip install --no-index --find-links {KIT} --find-links {KIT}/wheels playwright pillow", timeout=600)
attempts.append(("pip from kit", rc, t, out[-1500:]))
if rc != 0:
    rc, out, t = run("pip install playwright==1.60.0 pillow", timeout=600)
    attempts.append(("pip from PyPI 1.60.0", rc, t, out[-1500:]))

# Browser: look for a bundled Chromium in kit, else download it.
browser_env = dict(os.environ)
bundled = [p for p in KIT.rglob("*") if p.is_dir() and p.name.startswith("chromium")] if KIT.exists() else []
if bundled:
    browser_env["PLAYWRIGHT_BROWSERS_PATH"] = str(bundled[0].parent)
    attempts.append(("bundled chromium", 0, 0, f"PLAYWRIGHT_BROWSERS_PATH={bundled[0].parent}\n" + "\n".join(map(str, bundled[:10]))))
check = "python -c \"from playwright.sync_api import sync_playwright as s; p=s().start(); b=p.chromium.launch(); print('chromium ok', b.version); b.close(); p.stop()\""
rc, out, t = run(check, timeout=180, env=browser_env)
attempts.append(("launch check", rc, t, out[-1500:]))
if rc != 0:
    browser_env.pop("PLAYWRIGHT_BROWSERS_PATH", None)
    rc2, out2, t2 = run("python -m playwright install --with-deps chromium", timeout=900)
    attempts.append(("playwright install --with-deps chromium", rc2, t2, out2[-1500:]))
    rc, out, t = run(check, timeout=180, env=browser_env)
    attempts.append(("launch check 2", rc, t, out[-1500:]))
PLAYWRIGHT_OK = rc == 0
rep("Playwright install", f"Working: {PLAYWRIGHT_OK}\n\n" + "\n\n".join(
    f"### {n} (rc={r}, {tt}s)\n{block(o, 3000)}" for n, r, tt, o in attempts))
""")

md("## Part 4: baseline agents on every sample game")

code(r'''
AG = OUT / "agents"
AG.mkdir(exist_ok=True)

COMMON = r"""
import base64, io, json, os, time, traceback

LOG = os.environ.get("GGA_STEP_LOG", "/kaggle/working/phase0/logs/steps.jsonl")
FRAMES = os.environ.get("GGA_FRAME_DIR", "")
SAVE_AT = [0.5, 5, 15, 30, 45, 58, 120, 300, 590]

def _attr(o, k, d=None):
    if isinstance(o, dict):
        return o.get(k, d)
    return getattr(o, k, d)

def _save_image(img, path):
    try:
        if hasattr(img, "save"):
            img.save(path); return "PIL"
        if isinstance(img, (bytes, bytearray)):
            open(path, "wb").write(img); return "bytes"
        if isinstance(img, str):
            s = img.split(",", 1)[1] if img.startswith("data:") else img
            open(path, "wb").write(base64.b64decode(s)); return "base64 str"
        return "unknown " + type(img).__name__
    except Exception as e:
        return "save failed " + repr(e)

class _Logger:
    def __init__(self):
        os.makedirs(os.path.dirname(LOG), exist_ok=True)
        self.f = open(LOG, "a")
        self.t0 = time.monotonic()
        self.n = 0
        self.saved = set()
        self.dumped_types = False

    def log(self, obs, extra=None):
        t = time.monotonic() - self.t0
        self.n += 1
        info = _attr(obs, "info")
        frames = _attr(obs, "frames") or []
        hist = _attr(obs, "history") or []
        el = _attr(obs, "elapsed_s")
        rec = {"n": self.n, "wall_s": round(t, 4), "elapsed_s": el,
               "remaining_s": _attr(info, "remaining_s"),
               "w": _attr(info, "width"), "h": _attr(info, "height"),
               "n_frames": len(frames), "n_history": len(hist),
               "last_action": repr(_attr(obs, "last_action"))[:300]}
        if not self.dumped_types:
            self.dumped_types = True
            rec["obs_type"] = type(obs).__name__
            rec["obs_fields"] = sorted(k for k in (obs.keys() if isinstance(obs, dict) else dir(obs)) if not k.startswith("_"))
            rec["image_type"] = type(_attr(obs, "image")).__name__
            rec["frame_type"] = type(frames[0]).__name__ if frames else None
            rec["info_repr"] = repr(info)[:3000]
        if FRAMES and el is not None:
            for s in SAVE_AT:
                if s not in self.saved and el >= s:
                    self.saved.add(s)
                    rec["saved_frame"] = _save_image(_attr(obs, "image"), os.path.join(FRAMES, f"t{int(s):03d}.jpg"))
                    break
        if extra:
            rec.update(extra)
        self.f.write(json.dumps(rec, default=str) + "\n"); self.f.flush()

def _action(tool, **params):
    from gga.protocol import Action
    return Action(tool=tool, params=params)
"""

(AG / "stub_agent.py").write_text(COMMON + r"""

class Agent:
    def __init__(self):
        self.L = _Logger()

    def step(self, obs, tools):
        try:
            self.L.log(obs, {"tools_type": type(tools).__name__, "tools_repr": repr(tools)[:500]} if self.L.n == 0 else None)
            return _action("skip")
        except Exception:
            self.L.f.write(json.dumps({"error": traceback.format_exc()}) + "\n"); self.L.f.flush()
            raise
""")

(AG / "slow_agent.py").write_text(COMMON + r"""

class Agent:
    # Sleeps 0.7 s per call: shows whether step() calls queue or the game keeps running.
    def __init__(self):
        self.L = _Logger()

    def step(self, obs, tools):
        self.L.log(obs)
        time.sleep(0.7)
        return _action("skip")
""")

(AG / "random_agent.py").write_text(COMMON + r"""
import random
KEYS = ["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown", " ", "Enter", "z", "x"]

class Agent:
    def __init__(self):
        self.L = _Logger()
        self.rng = random.Random(0)

    def step(self, obs, tools):
        self.L.log(obs)
        try:
            info = _attr(obs, "info")
            w, h = int(_attr(info, "width") or 640), int(_attr(info, "height") or 480)
            r = self.rng.random()
            if r < 0.3:
                return _action("skip")
            if r < 0.6:
                return _action("click", x=self.rng.randrange(w), y=self.rng.randrange(h))
            return _action("press_key", key=self.rng.choice(KEYS))
        except Exception:
            self.L.f.write(json.dumps({"error": traceback.format_exc()}) + "\n"); self.L.f.flush()
            return _action("skip")
""")

# Writable working copy of the dataset root (kit stays a symlink).
WORK = Path("/kaggle/working/gga_root")
shutil.rmtree(WORK, ignore_errors=True)
WORK.mkdir()
for e in ROOT.iterdir():
    if e.name == "kit":
        os.symlink(e, WORK / e.name)
    elif e.is_dir():
        shutil.copytree(e, WORK / e.name)
    else:
        shutil.copy2(e, WORK / e.name)

rc, out, _ = run("python -m gga.game --help", cwd=WORK, timeout=120, env=browser_env)
rep("gga.game --help", block(out))

GAMES = sorted({p.stem for p in (WORK / "assets").iterdir()}) if (WORK / "assets").exists() else []
rep("Sample games found in assets/", ", ".join(GAMES) or "none")
''')

code(r"""
import statistics as st

def summarize(log_path):
    recs, errs = [], []
    if Path(log_path).exists():
        for line in open(log_path):
            try:
                r = json.loads(line)
            except Exception:
                continue
            (errs if "error" in r else recs).append(r)
    if not recs:
        return {"calls": 0, "errors": errs[:2]}
    walls = [r["wall_s"] for r in recs]
    gaps = [b - a for a, b in zip(walls, walls[1:])]
    els = [r["elapsed_s"] for r in recs if isinstance(r.get("elapsed_s"), (int, float))]
    s = {"calls": len(recs), "wall_span_s": round(walls[-1] - walls[0], 2),
         "elapsed_span_s": round(els[-1] - els[0], 2) if len(els) > 1 else None,
         "gap_median_ms": round(1000 * st.median(gaps), 1) if gaps else None,
         "gap_p90_ms": round(1000 * sorted(gaps)[int(0.9 * len(gaps))], 1) if gaps else None,
         "n_frames_median": st.median([r["n_frames"] for r in recs]),
         "size": (recs[0].get("w"), recs[0].get("h")),
         "first_record": recs[0], "last_record": recs[-1], "errors": errs[:2]}
    return s

results = []
if RUN_BASELINES and PLAYWRIGHT_OK and GAMES:
    plan = [(g, a) for g in GAMES for a in ("stub", "random")] + [(GAMES[0], "slow")]
    for game, agent in plan:
        tag = f"{game}__{agent}"
        log = OUT / "logs" / f"{tag}.jsonl"
        fdir = OUT / "frames" / game
        fdir.mkdir(parents=True, exist_ok=True)
        env = dict(browser_env, GGA_HEADLESS="1", GGA_STEP_LOG=str(log),
                   GGA_FRAME_DIR=str(fdir) if agent == "stub" else "")
        cmd = f"python -m gga.game --game {game} --agent {AG / (agent + '_agent.py')} --minutes {BASELINE_MINUTES}"
        rc, out, t = run(cmd, cwd=WORK, timeout=60 * BASELINE_MINUTES + 600, env=env)
        (OUT / "logs" / f"{tag}.stdout.txt").write_text(out)
        s = summarize(log)
        results.append({"game": game, "agent": agent, "rc": rc, "wall_s": t, **{k: v for k, v in s.items() if k not in ("first_record", "last_record")}})
        rep(f"Run {tag}", f"`{cmd}` rc={rc} in {t}s\n\nSummary:\n{block(json.dumps(s, indent=1, default=str), 5000)}\n\nOutput tail:\n{block(out[-3000:], 3000)}")
    tbl = "| game | agent | rc | wall s | calls | gap median ms | gap p90 ms | elapsed span s | frames/call |\n|---|---|---|---|---|---|---|---|---|\n"
    for r in results:
        tbl += f"| {r['game']} | {r['agent']} | {r['rc']} | {r['wall_s']} | {r['calls']} | {r.get('gap_median_ms')} | {r.get('gap_p90_ms')} | {r.get('elapsed_span_s')} | {r.get('n_frames_median')} |\n"
    rep("Baseline summary", tbl)
else:
    rep("Baselines skipped", f"RUN_BASELINES={RUN_BASELINES}, PLAYWRIGHT_OK={PLAYWRIGHT_OK}, games={GAMES}")
""")

md("## Part 5: VLM latency on this GPU (needs Internet)")

code(r'''
VLM_SCRIPT = OUT / "vlm_latency.py"
VLM_SCRIPT.write_text(r"""
import json, sys, time, traceback
import torch
from PIL import Image
from transformers import AutoModelForImageTextToText, AutoProcessor

model_id, img_path, out_path = sys.argv[1], sys.argv[2], sys.argv[3]
res = {"model": model_id, "gpu": [torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())]}
try:
    dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
    res["dtype"] = str(dtype)
    t0 = time.time()
    proc = AutoProcessor.from_pretrained(model_id)
    model = AutoModelForImageTextToText.from_pretrained(model_id, torch_dtype=dtype, device_map="auto")
    res["load_s"] = round(time.time() - t0, 1)
    base = Image.open(img_path).convert("RGB")
    prompt = ("You are playing a video game. In one short line: what is on screen, "
              "and which single key or click should be pressed next?")
    res["runs"] = []
    for side in (448, 896):
        im = base.copy(); im.thumbnail((side, side))
        msgs = [{"role": "user", "content": [{"type": "image", "image": im}, {"type": "text", "text": prompt}]}]
        inputs = proc.apply_chat_template(msgs, add_generation_prompt=True, tokenize=True,
                                          return_dict=True, return_tensors="pt").to(model.device)
        n_in = inputs["input_ids"].shape[1]
        times, n_out, text = [], 0, ""
        for i in range(6):
            torch.cuda.synchronize(); t = time.time()
            with torch.inference_mode():
                g = model.generate(**inputs, max_new_tokens=32, do_sample=False)
            torch.cuda.synchronize()
            if i > 0:
                times.append(time.time() - t)
            n_out = g.shape[1] - n_in
            text = proc.batch_decode(g[:, n_in:], skip_special_tokens=True)[0]
        times.sort()
        res["runs"].append({"image_side": side, "image_size": list(im.size), "input_tokens": n_in,
                            "output_tokens": int(n_out), "median_ms": round(1000 * times[len(times) // 2]),
                            "min_ms": round(1000 * times[0]), "max_ms": round(1000 * times[-1]),
                            "sample_output": text[:200]})
    res["peak_mem_gb"] = round(max(torch.cuda.max_memory_allocated(i) for i in range(torch.cuda.device_count())) / 1e9, 1)
except Exception:
    res["error"] = traceback.format_exc()[-3000:]
json.dump(res, open(out_path, "w"), indent=1)
""")

vlm = []
if RUN_VLM:
    try:
        import torch
        has_gpu = torch.cuda.is_available()
    except Exception:
        has_gpu = False
    if not has_gpu:
        rep("VLM latency skipped", "No GPU visible. Set Accelerator to a GPU and rerun this part.")
    else:
        rc, out, t = run("pip install -U transformers accelerate pillow qwen-vl-utils num2words", timeout=900)
        rep("pip transformers", f"rc={rc} in {t}s\n{block(out[-2000:], 2000)}")
        frames = sorted((OUT / "frames").rglob("t015.jpg")) or sorted((OUT / "frames").rglob("*.jpg"))
        img = frames[0] if frames else None
        if img is None:
            from PIL import Image, ImageDraw
            img = OUT / "synthetic.jpg"
            im = Image.new("RGB", (960, 540), (30, 30, 60)); d = ImageDraw.Draw(im)
            d.rectangle([100, 400, 160, 460], fill=(240, 200, 0)); d.rectangle([0, 460, 960, 540], fill=(60, 160, 60))
            d.text((20, 20), "SCORE 120  LIVES 3", fill=(255, 255, 255)); im.save(img)
        for m in VLM_CANDIDATES:
            o = OUT / "logs" / ("vlm_" + m.replace("/", "__") + ".json")
            rc, out, t = run(f"python {VLM_SCRIPT} {m} {img} {o}", timeout=1800)
            r = json.loads(o.read_text()) if o.exists() else {"model": m, "error": out[-3000:]}
            r["total_s"] = t
            vlm.append(r)
            print(m, "error" if "error" in r else [x["median_ms"] for x in r["runs"]])
        tbl = "| model | GPU | dtype | load s | peak GB | 448px median ms | 896px median ms | in tokens (448/896) | note |\n|---|---|---|---|---|---|---|---|---|\n"
        for r in vlm:
            runs = {x["image_side"]: x for x in r.get("runs", [])}
            note = (r.get("error", "").strip().splitlines() or [""])[-1][:120]
            tbl += (f"| {r['model']} | {', '.join(r.get('gpu', []))} | {r.get('dtype')} | {r.get('load_s')} | {r.get('peak_mem_gb')} | "
                    f"{runs.get(448, {}).get('median_ms')} | {runs.get(896, {}).get('median_ms')} | "
                    f"{runs.get(448, {}).get('input_tokens')}/{runs.get(896, {}).get('input_tokens')} | {note} |\n")
        rep("VLM latency (transformers, 32 new tokens, greedy, median of 5)", f"Image: `{img}`\n\n" + tbl)
''')

md("## Part 6: package the report")

code(r"""
shutil.make_archive("/kaggle/working/phase0_report", "zip", OUT)
print(REPORT.read_text()[:20000])
print("\nDownload /kaggle/working/phase0_report.zip from the Output panel.",
      round(os.path.getsize('/kaggle/working/phase0_report.zip') / 1e6, 1), "MB")
""")

nb = nbf.v4.new_notebook()
nb["cells"] = cells
nb["metadata"] = {
    "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
    "language_info": {"name": "python"},
}
os.makedirs(os.path.dirname(OUT), exist_ok=True)
nbf.write(nb, OUT)
print("wrote", os.path.normpath(OUT))
