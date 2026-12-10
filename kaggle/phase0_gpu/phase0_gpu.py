"""Phase 0 on Kaggle's RTX Pro 6000 (internet off): render speed of the 4 sample games and VLM latency.

Part A plays each sample game for 1 game-minute with the organizers' sample agent and records how fast the
game renders here (render_stats) and a mid-game frame. Part B times open VLMs from Kaggle Models on those
frames: prefill (1 new token) and a 48-token greedy reply, at 512 and 1024 px long side, each model in its
own process. Everything goes to /kaggle/working/phase0_gpu_report.{json,md}.
"""
import io
import json
import os
import subprocess
import sys
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

WORK = Path(os.environ.get("P0_WORK", "/kaggle/working"))
INPUT = Path(os.environ.get("P0_INPUT", "/kaggle/input"))
MODELS = [  # (label, variation slug as it appears in the input path)
    ("Qwen3-VL-4B-Instruct (bf16)", "4b-instruct"),
    ("Gemma-4-E4B-it (bf16)", "gemma-4-e4b-it"),
    ("Qwen3-VL-8B-Instruct (bf16)", "8b-instruct"),
    ("Gemma-4-12B-it QAT w4a16 (dequantized to bf16)", "gemma-4-12b-it-qat-w4a16-ct"),
    ("Gemma-4-26B-A4B-it (bf16, MoE)", "gemma-4-26b-a4b-it"),
    ("Gemma-4-31B-it QAT w4a16 (dequantized to bf16)", "gemma-4-31b-it-qat-w4a16-ct"),
]
GAME_SECONDS = float(os.environ.get("P0_GAME_SECONDS", "60"))
GAMES = os.environ.get("P0_GAMES", "off_line,asteroid_capitalist,blarglike,cavebots").split(",")
RULES = """You play a real-time browser game from screenshots. The game keeps running while you decide.
Goal: the highest score described in the brief. Reply with one JSON action, for example
{"tool":"press_key","params":{"key":"Space"}} or {"tool":"click","params":{"x":500,"y":500}}
or {"tool":"sequence","params":{"steps":[{"keys":["ArrowRight"],"duration_ms":0}]}}.
Coordinates are on a 0-999 grid over the image."""


def sh(cmd, timeout=600):
    p = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout)
    return (p.stdout + p.stderr).strip()


# ----------------------------------------------------------------------------- model worker (own process)
# Written to a file and run with python, so each model gets a fresh process and GPU.
WORKER_SRC = r'''
import json, sys, time, traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
RULES = __RULES__
def model_worker(model_dir, label, images, out_path):
    res = {"label": label, "dir": str(model_dir)}
    try:
        import torch
        from PIL import Image
        from transformers import AutoConfig, AutoModelForImageTextToText, AutoProcessor
        import transformers
        res["transformers"] = transformers.__version__
        files = sorted(Path(model_dir).rglob("*.safetensors"))
        res["weights_gb"] = round(sum(f.stat().st_size for f in files) / 1e9, 1)
        t = time.time()                      # read the weights in 16 streams first, as the starters do
        piece = 64 * 2**20
        jobs = [(f, o) for f in files for o in range(0, f.stat().st_size, piece)]

        def read(job):
            with open(job[0], "rb") as fh:
                fh.seek(job[1])
                fh.read(piece)
        with ThreadPoolExecutor(16) as pool:
            list(pool.map(read, jobs))
        res["read_s"] = round(time.time() - t, 1)
        t = time.time()
        config = AutoConfig.from_pretrained(model_dir)
        qc = getattr(config, "quantization_config", None)
        if isinstance(qc, dict) and qc.get("quant_method") == "compressed-tensors":
            qc["dequantize"] = True
        processor = AutoProcessor.from_pretrained(model_dir)
        model = AutoModelForImageTextToText.from_pretrained(model_dir, config=config, dtype=torch.bfloat16,
                                                            device_map="cuda" if torch.cuda.is_available() else "cpu")
        try:
            from compressed_tensors.offload import remove_dispatch
            remove_dispatch(model)
        except Exception:
            pass
        model.eval()
        res["load_s"] = round(time.time() - t, 1)
        res["runs"] = []
        for img_path in images:
            base = Image.open(img_path).convert("RGB")
            for side in (512, 1024):
                im = base.copy()
                im.thumbnail((side, side))
                messages = [{"role": "system", "content": [{"type": "text", "text": RULES}]},
                            {"role": "user", "content": [{"type": "image"}, {"type": "text", "text":
                             "Brief: a racing game. Controls: arrow keys. Previous action: none. Your action:"}]}]
                text = processor.apply_chat_template(messages, add_generation_prompt=True, tokenize=False)
                inputs = processor(text=[text], images=[im], return_tensors="pt").to(model.device)
                n_in = int(inputs["input_ids"].shape[1])
                timing = {}
                for n_new in (1, 48):
                    ts = []
                    for i in range(4):          # first is warm-up
                        (torch.cuda.synchronize() if torch.cuda.is_available() else None)
                        t = time.time()
                        with torch.inference_mode():
                            g = model.generate(**inputs, max_new_tokens=n_new, min_new_tokens=n_new, do_sample=False)
                        (torch.cuda.synchronize() if torch.cuda.is_available() else None)
                        if i:
                            ts.append(time.time() - t)
                    ts.sort()
                    timing[n_new] = ts[len(ts) // 2]
                    out_text = processor.decode(g[0, n_in:], skip_special_tokens=True)
                res["runs"].append({"image": Path(img_path).name, "side": side, "size": list(im.size),
                                    "input_tokens": n_in, "prefill_ms": round(1000 * timing[1]),
                                    "reply48_ms": round(1000 * timing[48]),
                                    "decode_tok_s": round(47 / max(1e-6, timing[48] - timing[1]), 1),
                                    "sample": out_text[:160]})
        res["peak_gb"] = round(torch.cuda.max_memory_allocated() / 1e9, 1) if torch.cuda.is_available() else None
    except Exception:
        res["error"] = traceback.format_exc()[-2500:]
    Path(out_path).write_text(json.dumps(res, indent=1))

model_worker(sys.argv[1], sys.argv[2], json.loads(sys.argv[3]), sys.argv[4])
'''.replace("__RULES__", repr(RULES))

# ----------------------------------------------------------------------------- main
report = {"started": time.strftime("%Y-%m-%d %H:%M:%S")}
report["env"] = {k: sh(c) for k, c in {
    "gpu": "nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader",
    "cpus": "nproc", "ram": "free -g | head -2", "disk": "df -h /kaggle/working /tmp | tail -2",
    "python": "python --version",
    "packages": "pip list 2>/dev/null | grep -i -E '^(torch|transformers|accelerate|vllm|sglang|playwright|"
                "compressed-tensors|flash.attn|fastapi|uvicorn) '"}.items()}
print(json.dumps(report["env"], indent=1), flush=True)

harness = next(INPUT.rglob("gga/protocol.py")).parents[1]
kit = next(INPUT.rglob("kit/wheels")).parent
report["inputs"] = sh(f"ls -d {INPUT}/*/ {INPUT}/*/*/ 2>/dev/null | head -50")

# Part A: setup as the starters do, then play each sample game for a minute.
t = time.time()
if os.environ.get("P0_SKIP_SETUP"):          # local test: browsers and packages already in place
    report["setup"] = "skipped"
else:
  report["setup"] = sh(f"cp -r {kit}/browsers /tmp && chmod -R +x /tmp/browsers && "
                     f"dpkg -i {kit}/debs/*.deb > /dev/null 2>&1; "
                     f"pip install -q --no-index --find-links {kit}/wheels playwright compressed-tensors 2>&1 | tail -3",
                     timeout=900)
  subprocess.Popen(["Xvfb", ":99", "-screen", "0", "1920x1080x24"], stdout=subprocess.DEVNULL,
                 stderr=subprocess.DEVNULL)
sys.path.insert(0, str(harness))
sys.path.insert(0, str(harness / "submission"))
os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", "/tmp/browsers")
os.environ.update(GGA_ROOT=str(harness), GGA_SEED="0")
if not os.environ.get("P0_SKIP_SETUP"):
    os.environ["DISPLAY"] = ":99"
report["setup_s"] = round(time.time() - t, 1)
print("setup", report["setup_s"], "s", flush=True)

frames_dir = WORK / "frames"
frames_dir.mkdir(exist_ok=True)
report["render"] = []
for game_id in GAMES:
    rec = {"game": game_id}
    try:
        from gga.game import Game
        import agent as sample_agent
        t0 = time.time()
        game = Game(game_id)
        game.initialize({"minutes": GAME_SECONDS / 60})
        rec["init_s"] = round(time.time() - t0, 1)
        tools, ag, steps, saved = game.tools(), sample_agent.Agent(), 0, False
        t1 = time.time()
        while not game.is_terminal():
            obs = game.get_observation()
            if not saved and obs.elapsed_s >= min(30, GAME_SECONDS / 2):
                (frames_dir / f"{game_id}.jpg").write_bytes(obs.image)
                saved = True
            a = ag.step(obs, tools)
            game.handle_tool(a.tool, a.params)
            steps += 1
        rec.update(play_wall_s=round(time.time() - t1, 1), steps=steps, elapsed_s=round(game.elapsed_s, 1))
        rs = game.render_stats
        rs = (rs() if callable(rs) else rs) or {}
        rec["render_stats"] = {k: rs.get(k) for k in ("speed", "game_s", "episode_wall_s", "load_s", "gl_renderer",
                                                       "webgl", "headless", "cpus", "hangs", "wall_capped_s")}
        game.stop()
    except Exception:
        rec["error"] = traceback.format_exc()[-2500:]
    report["render"].append(rec)
    print(json.dumps(rec)[:600], flush=True)
    (WORK / "phase0_gpu_report.json").write_text(json.dumps(report, indent=1))

# Part B: VLM latency, one process per model.
images = [str(p) for p in sorted(frames_dir.glob("*.jpg"))][:2] or []
if not images:
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (1600, 1000), (20, 20, 40))
    ImageDraw.Draw(im).rectangle([700, 450, 760, 510], fill=(240, 200, 0))
    im.save(frames_dir / "synthetic.jpg")
    images = [str(frames_dir / "synthetic.jpg")]
report["images"] = images
report["latency"] = []
WORKER = WORK / "vlm_worker.py"
WORKER.write_text(WORKER_SRC)
cfgs = [p.parent for p in INPUT.rglob("config.json")]
for label, slug in MODELS:
    dirs = [d for d in cfgs if slug in d.parts and any(d.glob("*.safetensors"))]
    if not dirs:
        report["latency"].append({"label": label, "error": f"no input folder with '{slug}' and safetensors"})
        continue
    out = WORK / f"lat_{slug}.json"
    t = time.time()
    try:
        log = sh(f"{sys.executable} {WORKER} '{dirs[0]}' '{label}' '{json.dumps(images)}' {out}",
                 timeout=2400)
    except subprocess.TimeoutExpired:
        log = "TIMEOUT after 2400 s"
    r = json.loads(out.read_text()) if out.exists() else {"label": label, "error": log[-2500:]}
    r["total_s"] = round(time.time() - t, 1)
    report["latency"].append(r)
    print(json.dumps({k: r.get(k) for k in ("label", "load_s", "read_s", "peak_gb", "error")})[:800], flush=True)
    (WORK / "phase0_gpu_report.json").write_text(json.dumps(report, indent=1))

# Markdown summary
md = ["# Phase 0 GPU report", "", f"GPU: {report['env']['gpu']}  ", f"CPUs: {report['env']['cpus']}", "",
      "## Render speed (sample agent, 1 game-minute)", "",
      "| game | speed | game s | play wall s | load s | GL renderer | error |", "|---|---|---|---|---|---|---|"]
for r in report["render"]:
    rs = r.get("render_stats", {})
    md.append(f"| {r['game']} | {rs.get('speed')} | {rs.get('game_s')} | {r.get('play_wall_s')} | {rs.get('load_s')} | "
              f"{str(rs.get('gl_renderer'))[:60]} | {(r.get('error') or '').strip().splitlines()[-1:] } |")
md += ["", "## VLM latency (transformers, bf16, greedy; median of 3 after a warm-up)", "",
       "| model | weights GB | load s | peak GB | image | px | input tok | prefill ms | 48-token reply ms | decode tok/s |",
       "|---|---|---|---|---|---|---|---|---|---|"]
for r in report["latency"]:
    if "error" in r:
        md.append(f"| {r['label']} | | | | | | | | | error: {r['error'].strip().splitlines()[-1][:120]} |")
        continue
    for x in r["runs"]:
        md.append(f"| {r['label']} | {r.get('weights_gb')} | {r.get('load_s')} | {r.get('peak_gb')} | {x['image']} | "
                  f"{x['size'][0]}x{x['size'][1]} | {x['input_tokens']} | {x['prefill_ms']} | {x['reply48_ms']} | "
                  f"{x['decode_tok_s']} |")
(WORK / "phase0_gpu_report.md").write_text("\n".join(md) + "\n")
print("\n".join(md))
