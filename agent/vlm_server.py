"""Local VLM planner server for agent/agent.py.

POST /plan with JSON {image (base64 JPEG), brief, controls, notes, t, width, height, frozen_s}
returns {"note": str, "do": [[op, ...], ...], "lat": seconds} where ops use a 0-999 grid:
  ["click", x, y] ["click", x, y, "right"] ["move", x, y] ["key", "ArrowLeft", ms] ["hold", "a+d", ms]
  ["drag", x1, y1, x2, y2] ["type", "text"] ["wait", ms] ["scroll", dy]
GET /health returns {"ok": true, "model": ...}.

Backends (env GGA_VLM_BACKEND):
  transformers  (default) loads GGA_VLM_MODEL (a local path or HF id) with AutoModelForImageTextToText.
  mock          no model: answers with a fixed exploratory plan, for testing the plumbing on CPU.
Nothing in the prompt names a particular game: the model only sees the brief, the controls and the screen.

Run: python agent/vlm_server.py --port 8765 [--model PATH] [--backend mock]
"""
from __future__ import annotations

import argparse
import base64
import io
import json
import os
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SYSTEM = (
    "You control a browser game through mouse and keyboard. You see one screenshot. "
    "Your goal is the highest score the game shows. Read the brief and controls, look at the screen, "
    "decide what to do in the next 1-2 seconds. If a title, menu, pause or game-over screen is shown, "
    "start or restart the game (click the button you see, or press the key it names). "
    "Coordinates are on a 0-999 grid across the screenshot (0,0 top-left, 999,999 bottom-right). "
    "Reply with ONE line of JSON and nothing else: "
    '{"score": <the score shown on screen as a number, or null>, "pace": "<fast if playing well needs quick reflexes '
    'or constant input; slow if it needs reading, choosing, typing or planning; menu if a menu or game-over screen>", '
    '"note": "<what you see and intend, under 15 words>", '
    '"do": [<1-6 ops>]}. Ops: '
    '["click",x,y] ["click",x,y,"right"] ["dblclick",x,y] ["move",x,y] ["key","<KeyName>",ms] ["hold","<Key>+<Key>",ms] '
    '["drag",x1,y1,x2,y2] ["type","text"] ["wait",ms] ["scroll",dy]. '
    'Example: {"score": 12, "pace": "fast", "note": "enemy left, dodge right then fire", "do": [["hold","ArrowRight",400],["key","Space",100]]}. '
    "Key names: ArrowLeft ArrowRight ArrowUp ArrowDown Space Enter Escape Shift Tab Backspace, or a single "
    "character like a, w, 1. Prefer short holds (100-600 ms) for movement."
)


def build_user_text(p: dict) -> str:
    notes = "; ".join(p.get("notes") or [])[-400:]
    frozen = p.get("frozen_s") or 0
    s = (f"Game brief: {str(p.get('brief', ''))[:700]}\nControls: {str(p.get('controls', ''))[:300]}\n"
         f"Time played: {p.get('t', 0)} s.")
    if notes:
        s += f"\nYour recent notes (oldest first): {notes}"
    if p.get("last_do"):
        s += f"\nYour last ops: {json.dumps(p['last_do'])[:200]}"
    if p.get("score_trend"):
        s += f"\nScore you read on recent screens: {p['score_trend']}. If it is not rising, try a different approach."
    if frozen and frozen > 2:
        s += f"\nThe screen has not changed for {frozen} s: something different is needed."
    return s + "\nYour JSON:"


OPS = {"click", "dblclick", "move", "key", "hold", "drag", "type", "wait", "scroll"}


def parse_reply(text: str) -> dict:
    """Pull ops out of a model reply. A whole JSON object is preferred; a reply cut off mid-object (token
    limit) still yields every complete op, and the note and score if they came first."""
    out = {"note": "", "do": [], "score": None, "pace": None}
    obj = None
    m = re.search(r"\{.*\}", text, re.S)
    if m:
        raw = m.group(0)
        for cut in range(len(raw), 0, -1):  # tolerate trailing junk after the object
            if raw[cut - 1] != "}":
                continue
            try:
                obj = json.loads(raw[:cut])
                break
            except Exception:
                continue
    if isinstance(obj, dict):
        ops = obj.get("do") or []
        note, sc = obj.get("note", ""), obj.get("score")
    else:  # salvage
        ops = []
        for mm in re.finditer(r'\[\s*"(click|dblclick|move|key|hold|drag|type|wait|scroll)"[^\[\]]*\]', text):
            try:
                ops.append(json.loads(mm.group(0)))
            except Exception:
                pass
        n = re.search(r'"note"\s*:\s*"([^"]*)"', text)
        note = n.group(1) if n else ""
        s2 = re.search(r'"score"\s*:\s*(-?[0-9.]+)', text)
        sc = float(s2.group(1)) if s2 else None
    if isinstance(ops, list) and ops and isinstance(ops[0], str):
        ops = [ops]   # a single op written without the outer list: "do": ["click", 500, 300]
    out["note"] = str(note)[:120]
    pace = (obj.get("pace") if isinstance(obj, dict) else None) or (re.search(r'"pace"\s*:\s*"(\w+)"', text) or [None, None])[1]
    out["pace"] = pace if pace in ("fast", "slow", "menu") else None
    out["score"] = float(sc) if isinstance(sc, (int, float)) and not isinstance(sc, bool) else None
    for op in ops:
        if not isinstance(op, list) or not op or op[0] not in OPS:
            continue
        try:
            k = op[0]
            if k in ("click", "move", "dblclick"):
                o = [k, _g(op[1]), _g(op[2])] + (["right"] if len(op) > 3 and op[3] == "right" else [])
            elif k in ("key", "hold"):
                o = [k, str(op[1])[:40], int(op[2]) if len(op) > 2 else (120 if k == "key" else 500)]
            elif k == "drag":
                o = [k, _g(op[1]), _g(op[2]), _g(op[3]), _g(op[4])]
            elif k == "type":
                o = [k, str(op[1])[:20]]
            else:
                o = [k, int(op[1])]
            out["do"].append(o)
        except Exception:
            continue
    out["do"] = out["do"][:8]
    return out


def _g(v) -> int:
    return max(0, min(999, int(round(float(v)))))


class MockBackend:
    name = "mock"

    def __init__(self):
        self.n = 0

    def plan(self, p: dict) -> str:
        self.n += 1
        if (p.get("frozen_s") or 0) > 2:
            return '{"note": "screen frozen, try start", "do": [["key","Enter",100],["click",500,620]]}'
        opts = ['["key","ArrowRight",300]', '["key","ArrowLeft",300]', '["key","Space",100]', '["click",500,500]']
        return '{"score": %d, "pace": "%s", "note": "explore", "do": [%s]}' % (self.n // 7, ("fast", "slow")[self.n // 20 % 2], opts[self.n % len(opts)])


class HFBackend:
    def __init__(self, model_path: str, max_side: int, max_new: int):
        import torch
        from transformers import AutoModelForImageTextToText, AutoProcessor
        self.torch = torch
        self.name = os.path.basename(model_path.rstrip("/"))
        self.proc = AutoProcessor.from_pretrained(model_path)
        self.model = AutoModelForImageTextToText.from_pretrained(
            model_path, dtype=torch.bfloat16 if torch.cuda.is_available() else torch.float32,
            device_map="cuda" if torch.cuda.is_available() else None).eval()
        self.max_side, self.max_new = max_side, max_new

    def plan(self, p: dict) -> str:
        from PIL import Image
        img = Image.open(io.BytesIO(base64.b64decode(p["image"]))).convert("RGB")
        s = self.max_side / max(img.size)
        if s < 1:
            img = img.resize((max(1, int(img.width * s)), max(1, int(img.height * s))))
        msgs = [{"role": "system", "content": [{"type": "text", "text": SYSTEM}]},
                {"role": "user", "content": [{"type": "image", "image": img},
                                             {"type": "text", "text": build_user_text(p)}]}]
        inputs = self.proc.apply_chat_template(msgs, add_generation_prompt=True, tokenize=True,
                                               return_dict=True, return_tensors="pt").to(self.model.device)
        t = time.time()
        with self.torch.inference_mode():
            out = self.model.generate(**inputs, max_new_tokens=self.max_new, do_sample=False)
        n_in, n_out = inputs["input_ids"].shape[1], out.shape[1] - inputs["input_ids"].shape[1]
        self.last_timing = {"in_tok": int(n_in), "out_tok": int(n_out), "gen_s": round(time.time() - t, 3)}
        return self.proc.decode(out[0][n_in:], skip_special_tokens=True)


class Handler(BaseHTTPRequestHandler):
    backend = None
    lock = threading.Lock()
    stats = {"n": 0, "lat": 0.0, "bad": 0}

    def log_message(self, *a):  # quiet
        pass

    def _send(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        if self.path.startswith("/health"):
            self._send(200, {"ok": True, "model": self.backend.name, **self.stats})
        else:
            self._send(404, {})

    def do_POST(self):
        if not self.path.startswith("/plan"):
            return self._send(404, {})
        try:
            p = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
            t = time.time()
            with self.lock:  # one generation at a time; the agent only keeps the newest request anyway
                text = self.backend.plan(p)
            out = parse_reply(text)
            tm = getattr(self.backend, "last_timing", {})
            if self.stats["n"] < 30 or not out["do"] and self.stats["bad"] < 60:   # samples for diagnosis
                print("RAW", json.dumps(text[:400]), json.dumps(tm), flush=True)
            for k, v in tm.items():
                self.stats[k] = self.stats.get(k, 0) + v
            out["lat"] = round(time.time() - t, 3)
            out["raw"] = text[:300]
            st = self.stats
            st["n"] += 1
            st["lat"] += out["lat"]
            st["bad"] += 0 if out["do"] else 1
            self._send(200, out)
        except Exception as e:
            self._send(500, {"error": repr(e)[:300]})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=int(os.environ.get("GGA_VLM_PORT", "8765")))
    ap.add_argument("--backend", default=os.environ.get("GGA_VLM_BACKEND", "transformers"))
    ap.add_argument("--model", default=os.environ.get("GGA_VLM_MODEL", ""))
    ap.add_argument("--max-side", type=int, default=int(os.environ.get("GGA_VLM_MAX_SIDE", "768")))
    ap.add_argument("--max-new", type=int, default=int(os.environ.get("GGA_VLM_MAX_NEW", "120")))
    a = ap.parse_args()
    Handler.backend = MockBackend() if a.backend == "mock" else HFBackend(a.model, a.max_side, a.max_new)
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), Handler)
    print(f"vlm_server ready on {a.port} backend={Handler.backend.name}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    sys.exit(main())
