"""Kaggle GPU probe: raw planner replies and latency on saved screenshots, per image size and token limit."""
import base64, json, sys, time
from pathlib import Path

INPUT = Path("/kaggle/input")
code = next(INPUT.rglob("agent/vlm_server.py")).parent
sys.path.insert(0, str(code))
import vlm_server as V

model = next(p.parent for p in INPUT.rglob("config.json") if (p.parent / "preprocessor_config.json").exists())
print("model", model, flush=True)
briefs = {"consent_wall": ("Pop rising bubbles before they escape.", "Mouse click."),
          "tutorial_gate": ("Fly a ship and collect orbs.", "Mouse for menus, keyboard to fly."),
          "dom_bakery": ("Run a bakery. Bake bread and buy upgrades.", "Mouse: click the page buttons."),
          "click_targets_over": ("Click the targets before they shrink away.", "Click START or press Enter. Mouse.")}
for side, new in [(768, 120), (512, 120), (512, 80)]:
    be = V.HFBackend(str(model), side, new) if side == 768 else be
    be.max_side, be.max_new = side, new
    for name, (brief, ctl) in briefs.items():
        img = base64.b64encode((code / "testdata" / f"{name}.jpg").read_bytes()).decode()
        p = {"image": img, "brief": brief, "controls": ctl, "t": 5.0, "notes": [], "frozen_s": 0}
        t = time.time(); raw = be.plan(p); dt = time.time() - t
        print(json.dumps({"side": side, "max_new": new, "game": name, "lat": round(dt, 2), "raw": raw,
                          "parsed": V.parse_reply(raw)}), flush=True)
