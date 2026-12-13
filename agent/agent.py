"""Generalist agent v1: a fast, never-blocking controller plus an optional background VLM planner.

step() always returns within a few milliseconds. It never waits on a model:
  * Controls are parsed from the brief (keys, mouse use), so nothing is keyed on a game id.
  * An opener gets past title, menu and game-over screens (Enter, Space, clicks on bright/button-like spots).
  * A bandit over "macro actions" built from those controls explores, preferring actions that visibly change
    the screen; a frozen screen triggers the opener again (game over, menus, waiting for input).
  * If a VLM server is reachable (env GGA_VLM_URL, see agent/vlm_server.py), a background thread asks it for
    a short plan every ~0.5-1 s. Plans become one `sequence` program; the fast layer replies `skip` while it runs.
Every code path returns a valid Action; any exception plays skip.
"""
from __future__ import annotations

import io
import json
import os
import random
import re
import threading
import math
import time
import urllib.request
from collections import deque

try:
    from gga.protocol import Action
except Exception:  # pragma: no cover - the harness always provides it
    from dataclasses import dataclass, field

    @dataclass
    class Action:
        tool: str
        params: dict = field(default_factory=dict)
        meta: dict = field(default_factory=dict)

try:
    import numpy as np
    from PIL import Image
except Exception:  # pragma: no cover
    np = None
    Image = None

FPS = 20
STEER = os.environ.get("GGA_STEER", "0") == "1"   # colour-goal steering: off until it beats the fast layer
PLAN_MAX_AGE_S = 8.0     # use a plan whose screenshot is at most this old
PLAN_TIMEOUT_S = 15.0    # ask again if no answer came back by then
GW, GH = 64, 40      # object grid (cells of 4x4 pixels on a 256x160 colour thumbnail)
ARROWS = ["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"]
WASD = ["w", "a", "s", "d"]


# ----------------------------------------------------------------------------- brief parsing
def parse_controls(text: str) -> dict:
    """Which inputs the brief mentions. Generic keyword rules only."""
    t = " " + (text or "") + " "
    low = t.lower()
    keys: list[str] = []

    def add(*ks):
        for k in ks:
            if k not in keys:
                keys.append(k)

    if re.search(r"arrow", low):
        add(*ARROWS)
    if re.search(r"\bwasd\b|\bw\s*,?\s*a\s*,?\s*s\s*,?\s*(and\s+|or\s+)?d\b", low):
        add(*WASD)
    if re.search(r"\bspace", low):
        add("Space")
    if re.search(r"\benter\b|\breturn\b", low):
        add("Enter")
    if re.search(r"\bshift\b", low):
        add("Shift")
    if re.search(r"\b(tab)\b", low):
        add("Tab")
    if re.search(r"\b(esc|escape)\b", low):
        add("Escape")
    # single letters named as keys: "press R", "keys Q, W, E or R", "J and K"
    for m in re.finditer(r"\b(?:press(?:ing)?|key|keys|hotkeys?|then)\s+((?:[A-Z0-9]\b(?:\s*,\s*|\s+or\s+|\s+and\s+|\s*/\s*)?)+)", t):
        for ch in re.findall(r"\b([A-Z0-9])\b", m.group(1)):
            add(ch.lower())
    for m in re.finditer(r"'([A-Za-z0-9])'", t):
        add(m.group(1).lower())
    for m in re.finditer(r"\b([A-Z0-9])\s*/\s*([A-Z0-9])\b", t):   # "A/D", "Q/E"
        add(m.group(1).lower(), m.group(2).lower())
    for m in re.finditer(r"\b([B-HJ-Z])\s+(?:to|for)\s+[a-z]", t):   # "W to walk", "F for fire" (not "A"/"I")
        add(m.group(1).lower())
    digits = bool(re.search(r"\b(digits?\b|number keys|type (the )?(answers?|digits|numbers?))", low))
    typing = bool(re.search(r"\btype\b|\btyping\b|\bletters\b|\bwords?\b", low))
    mouse = {
        "click": bool(re.search(r"click|tap|press (the )?(button|play|start)|mouse|pointer|aim|menu|button", low)),
        "right": bool(re.search(r"right[- ]click|right mouse", low)),
        "drag": bool(re.search(r"\bdrag", low)),
        "hold": bool(re.search(r"hold (down )?(the )?(left )?mouse|hold the (left )?button|charge|hold .*mouse button", low)),
        "move": bool(re.search(r"move the mouse|mouse to (aim|move|steer)|aim|hover|pointer", low)),
        "scroll": bool(re.search(r"scroll|wheel", low)),
    }
    if re.search(r"\bkeyboard\b", low) and len(keys) < 4:
        add(*ARROWS, "Space", "Enter", "z", "x", "j", "k", "1", "2", "3")
    if not keys and not any(mouse.values()):
        add(*ARROWS, "Space", "Enter")
        mouse["click"] = True
    any_key = bool(re.search(r"any key", low))
    text = bool(re.search(r"\btyp(e|es|ing)\b", low))   # the brief asks for typed text: reading, not reflexes
    # a score where lower wins (times, moves): a reading that rises is not progress
    lower = bool(re.search(r"\b(lower|smaller|fewer|less) is better\b|\b(fastest|best|lap|lowest|shortest) time\b|"
                           r"\bfewest\b|\bin as few\b", low))
    # aim-and-fire: the brief says to shoot / fire and aims with the mouse
    fire = bool(re.search(r"\b(fire|fires|firing|shoot|shoots|shooting|shot|blast)\b", low)) and \
        bool(mouse["move"] or mouse["hold"] or mouse["click"])
    return {"keys": keys, "digits": digits, "typing": typing, "mouse": mouse, "any_key": any_key, "text": text,
            "lower": lower, "fire": fire}


# ----------------------------------------------------------------------------- frames
class Frames:
    """Small grayscale thumbnails for change detection and stuck detection (a few ms per frame)."""

    def __init__(self):
        self.prev = None
        self.last = None
        self.last_rgb = None

    def thumb(self, jpeg: bytes):
        if Image is None or np is None:
            return None
        im = Image.open(io.BytesIO(jpeg))
        im.draft("L", (im.width // 8, im.height // 8))
        im = im.convert("L").resize((64, 40))
        return np.asarray(im, dtype=np.float32)

    def update(self, jpeg: bytes) -> float:
        cur = self.thumb(jpeg)
        if cur is None:
            return 0.0
        self.prev, self.last = self.last, cur
        self.last_rgb = self.color(jpeg)
        if self.prev is None:
            return 0.0
        return float(np.mean(np.abs(cur - self.prev)))

    def bright_spots(self, k: int = 4):
        """Centres of the k most object-like spots (see blobs), as fractions of the screen."""
        return [(b[0], b[1]) for b in self.blobs()[:k]]

    def color(self, jpeg: bytes):
        if Image is None or np is None:
            return None
        im = Image.open(io.BytesIO(jpeg))
        im.draft("RGB", (im.width // 4, im.height // 4))
        return np.asarray(im.convert("RGB").resize((GW * 4, GH * 4)), dtype=np.int16)

    def blobs(self, jpeg: bytes | None = None):
        """Objects that stand out from their background colour: [(x, y, area, score)], x/y in 0..1.

        Background = the most common coarse colour. Foreground cells on a 64x40 grid are flood-filled into
        components. A component bigger than 8% of the screen, or a rectangular one bigger than 2% (a dialog, a panel, a board,
        a small game canvas), is searched again with its own dominant
        colour as background, so buttons inside pop-ups are found too. Compact, mid-sized, contrasting
        components rank first (buttons, targets, pickups); huge regions and specks rank last."""
        img = self.color(jpeg) if jpeg is not None else self.last_rgb
        if img is None:
            return []
        out = []
        self._blobs_in(img, 0, 0, GH, GW, out, depth=0)
        out.sort(key=lambda b: -b[3])
        uniq = []   # the inner search can find a component again: keep the best-ranked copy
        for b in out:
            if not any(abs(b[0] - u[0]) < 0.01 and abs(b[1] - u[1]) < 0.01 and 0.7 < b[2] / max(u[2], 1e-9) < 1.4
                       for u in uniq):
                uniq.append(b)
        return uniq[:12]

    @staticmethod
    def _dominant(img):
        q = (img // 32).reshape(-1, 3)
        k = np.bincount(q[:, 0] * 64 + q[:, 1] * 8 + q[:, 2], minlength=512).argmax()
        return np.array([k // 64, (k // 8) % 8, k % 8]) * 32 + 16

    def _blobs_in(self, img, cy0, cx0, cy1, cx1, out, depth):
        """Components inside the cell box [cy0, cy1) x [cx0, cx1) of the 64x40 grid (4x4 pixels per cell)."""
        reg = img[cy0 * 4:cy1 * 4, cx0 * 4:cx1 * 4]
        hh, ww = cy1 - cy0, cx1 - cx0
        if hh < 2 or ww < 2:
            return
        diff = np.abs(reg - self._dominant(reg)).max(axis=2)
        mask = diff > 40
        cells = mask.reshape(hh, 4, ww, 4).mean(axis=(1, 3)) > 0.2
        seen = np.zeros_like(cells)
        ys, xs = np.nonzero(cells)
        for sy, sx in zip(ys, xs):
            if seen[sy, sx]:
                continue
            stack, comp = [(sy, sx)], []
            seen[sy, sx] = True
            while stack:
                y, x = stack.pop()
                comp.append((y, x))
                for ny, nx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                    if 0 <= ny < hh and 0 <= nx < ww and cells[ny, nx] and not seen[ny, nx]:
                        seen[ny, nx] = True
                        stack.append((ny, nx))
            y0, x0 = min(c[0] for c in comp), min(c[1] for c in comp)
            y1, x1 = max(c[0] for c in comp) + 1, max(c[1] for c in comp) + 1
            sub = mask[y0 * 4:y1 * 4, x0 * 4:x1 * 4]
            py, px = np.nonzero(sub)
            if len(py) == 0:
                continue
            n = len(comp)
            area = n / float(GW * GH)
            fill = n / float((y1 - y0) * (x1 - x0))
            # search inside big regions, and inside mid-sized ones only when rectangular (a panel, a dialog, a
            # small game canvas): inside a round object (a balloon, a coin) the bounding-box corners are just
            # background and would be ranked as targets
            panel = area > 0.08 or (area > 0.02 and fill > 0.85)
            if panel and depth < 2 and (y1 - y0) >= 3 and (x1 - x0) >= 3:
                self._blobs_in(img, cy0 + y0, cx0 + x0, cy0 + y1, cx0 + x1, out, depth + 1)
            con = float(diff[y0 * 4:y1 * 4, x0 * 4:x1 * 4][sub].mean()) / 255.0
            size_pen = 1.0 if 0.002 <= area <= 0.08 else (0.3 if area < 0.25 else 0.05)
            out.append((((px.mean() + x0 * 4 + 0.5) / 4 + cx0) / GW, ((py.mean() + y0 * 4 + 0.5) / 4 + cy0) / GH,
                        area, fill * con * size_pen * (1.15 if depth else 1.0)))


# ----------------------------------------------------------------------------- steering by colour goals
# Colour names a brief may use, with a few shades each (CSS names games often draw with).
COLOURS = {
    "red": [(220, 40, 40), (255, 0, 0), (178, 34, 34), (230, 57, 70)],
    "orange": [(255, 165, 0), (255, 140, 0), (255, 120, 40), (244, 162, 97)],
    "yellow": [(240, 220, 50), (255, 255, 0), (255, 215, 0)],
    "green": [(90, 190, 70), (154, 205, 50), (0, 128, 0), (50, 205, 50), (42, 157, 143)],
    "blue": [(40, 110, 240), (30, 144, 255), (0, 0, 255), (65, 105, 225), (69, 123, 157)],
    "cyan": [(40, 200, 220), (0, 255, 255)],
    "purple": [(140, 70, 200), (128, 0, 128), (106, 90, 205)],
    "pink": [(250, 120, 190), (255, 105, 180)],
    "white": [(245, 245, 245)],
    "black": [(20, 20, 20)],
    "grey": [(128, 128, 128)],
    "brown": [(140, 90, 50)],
}
COLOURS["gray"], COLOURS["gold"], COLOURS["lime"], COLOURS["violet"] = (
    COLOURS["grey"], COLOURS["yellow"], COLOURS["green"], COLOURS["purple"])
NEUTRAL = [(255, 222, 173), (240, 220, 180), (200, 200, 200), (60, 60, 60)]   # backgrounds that are none of the above
ATTRACT = r"collect|gather|grab|\bget\b|\beat|catch|pick up|stay on|keep on|follow|touch|reach|land on|pop|\bhit\b|shoot|destroy"
REPEL = r"avoid|dodge|evade|escape|don.?t touch|do not touch|away from|without touching|steer clear"


def parse_goals(text: str) -> dict:
    """Colour goals from the brief: 'collect blue squares' attracts, 'avoid orange squares' repels.
    Each clause is classified by its verb; the colour words in it take that class."""
    goals = {"attract": [], "repel": []}
    for clause in re.split(r"[.;,:!?]|\band\b|\bwhile\b|\bbut\b|\bthen\b", (text or "").lower()):
        names = [c for c in COLOURS if re.search(r"\b" + c + r"\b", clause)]
        if not names:
            continue
        kind = "repel" if re.search(REPEL, clause) else "attract" if re.search(ATTRACT, clause) else None
        if kind:
            for c in names:
                if c not in goals[kind]:
                    goals[kind].append(c)
    return goals


class Steer:
    """Find the player by what moves when a direction key is held, then steer it by the brief's colour goals.

    Every directional hold is a probe: objects (Frames.blobs) before and after it are matched by colour and
    size; each one that moved is filed under its signature and the key. The player is the signature whose
    motion depends on the key (opposite keys move it opposite ways); obstacles that fall or scroll move the
    same way whatever is pressed. Once known, each key's mean displacement is its effect, so inverted or
    rotated controls are learned rather than assumed. Steering: push away from nearby 'repel' colour,
    pull toward the nearest 'attract' colour, and do nothing while the player is already where it should be."""

    MIN_EVENTS = 2   # probes per key before the player is trusted

    def __init__(self, goals: dict):
        self.goals = goals
        self.stats: dict = {}       # signature -> key -> [displacements]
        self.player = None          # signature
        self.pos = None             # (x, y) last seen, 0..1
        self.key_vec: dict = {}     # key -> mean displacement of the player
        self.probe = None           # (key, grey thumbnail before)
        self.probes = 0             # deliberate probes made so far
        self.last_probe = None      # (key, moving clusters) of the previous probe
        self.obs: dict = {}         # key -> player displacements seen while it was held
        names = [n for n in COLOURS if n not in ("gray", "gold", "lime", "violet")]
        protos = [(n, c) for n in names for c in COLOURS[n]] + [("_", c) for c in NEUTRAL]
        self._proto_names = [n for n, _ in protos]
        self._protos = np.array([c for _, c in protos], dtype=np.float32) if np is not None else None

    def active(self) -> bool:
        return self.player is not None and bool(self.goals["attract"] or self.goals["repel"])

    # -- colour naming
    def name_of(self, rgb) -> str:
        d = ((self._protos - np.asarray(rgb, dtype=np.float32)) ** 2).sum(axis=1)
        return self._proto_names[int(d.argmin())]

    def masks(self, img):
        """Per pixel, the nearest named colour; boolean masks for the goal colours (the dominant colour excluded)."""
        small = img[::2, ::2].astype(np.float32)                       # 128 x 80
        d = ((small[:, :, None, :] - self._protos[None, None]) ** 2).sum(axis=3)
        idx = d.argmin(axis=2)
        names = np.array(self._proto_names)[idx]
        dom = np.bincount(idx.ravel()).argmax()
        names[idx == dom] = "_"
        out = {}
        for kind in ("attract", "repel"):
            m = np.zeros(idx.shape, dtype=bool)
            for c in self.goals[kind]:
                for alias, base in (("gray", "grey"), ("gold", "yellow"), ("lime", "green"), ("violet", "purple")):
                    c = base if c == alias else c
                m |= names == c
            out[kind] = m
        return out

    def signature(self, img, b):
        x, y, area = b[0], b[1], b[2]
        h, w = img.shape[:2]
        px = img[min(h - 1, int(y * h)), min(w - 1, int(x * w))]
        return (self.name_of(px), int(round(math.log2(max(area, 1e-5) * 1e4))))

    # -- learning which object is the player (motion, not colour: the player may overlap things of its colour)
    @staticmethod
    def flow(g0, g1, r=8, bs=4):
        """Coarse block motion between two 64x40 grey thumbnails: (moving clusters, grid flow).
        Each cluster: (x, y, dx, dy, blocks) in screen fractions, position after the motion."""
        H, W = g0.shape
        gh, gw = H // bs, W // bs
        pad = np.pad(g1, r, mode="edge")
        best = np.full((gh, gw), np.inf, dtype=np.float32)
        fx = np.zeros((gh, gw), dtype=np.int32)
        fy = np.zeros((gh, gw), dtype=np.int32)
        sad0 = None
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                sh = pad[r + dy:r + dy + H, r + dx:r + dx + W]
                sad = np.abs(sh - g0)[:gh * bs, :gw * bs].reshape(gh, bs, gw, bs).sum(axis=(1, 3))
                if dx == 0 and dy == 0:
                    sad0 = sad
                m = sad < best - 1e-3
                best[m], fx[m], fy[m] = sad[m], dx, dy
        moving = (np.abs(fx) + np.abs(fy) > 0) & (best < sad0 * 0.6) & (sad0 > 40 * bs)
        seen = np.zeros_like(moving)
        clusters = []
        for y0, x0 in zip(*np.nonzero(moving)):
            if seen[y0, x0]:
                continue
            stack, comp = [(y0, x0)], []
            seen[y0, x0] = True
            while stack:
                y, x = stack.pop()
                comp.append((y, x))
                for ny, nx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                    if (0 <= ny < gh and 0 <= nx < gw and moving[ny, nx] and not seen[ny, nx]
                            and abs(fx[ny, nx] - fx[y, x]) <= 2 and abs(fy[ny, nx] - fy[y, x]) <= 2):
                        seen[ny, nx] = True
                        stack.append((ny, nx))
            if len(comp) > 0.25 * gh * gw:
                continue   # the whole screen moved: a camera scroll, not an object
            mdx = float(np.mean([fx[c] for c in comp])) / W
            mdy = float(np.mean([fy[c] for c in comp])) / H
            cx = (float(np.mean([c[1] for c in comp])) + 0.5) / gw
            cy = (float(np.mean([c[0] for c in comp])) + 0.5) / gh
            clusters.append((cx + mdx, cy + mdy, mdx, mdy, len(comp)))
        return clusters

    def start_probe(self, key, grey):
        if grey is not None:
            self.probe = (key, grey.copy())

    def end_probe(self, grey):
        """Compare the moving objects of this probe with the previous one's: an object near where the last
        probe left one, moving differently now that a different key is held, is the player."""
        if self.probe is None or grey is None:
            return
        key, g0 = self.probe
        self.probe = None
        clusters = self.flow(g0, grey)
        last = self.last_probe
        self.last_probe = (key, clusters)
        if self.player is not None:   # known: follow it with the cluster that moves as this key should
            kv = self.key_vec.get(key)
            if kv is not None and clusters:
                def fit(c):
                    d = math.hypot(c[2] - kv[0], c[3] - kv[1]) + (math.hypot(c[0] - self.pos[0], c[1] - self.pos[1])
                                                                 if self.pos else 0)
                    return d
                c = min(clusters, key=fit)
                if math.hypot(c[2] - kv[0], c[3] - kv[1]) < max(0.03, 0.6 * math.hypot(*kv)):
                    self.pos = (c[0], c[1])
                    self.obs.setdefault(key, []).append((c[2], c[3]))
                    self._decide()
            return
        if last is None or last[0] == key:
            return
        best, best_v = None, 0.0
        for c in clusters:
            for q in last[1]:
                if min(c[4], q[4]) < 2:
                    continue   # a single block is too easily a mismatch
                start = (c[0] - c[2], c[1] - c[3])
                if math.hypot(start[0] - q[0], start[1] - q[1]) > 0.12:
                    continue
                n1, n2 = math.hypot(c[2], c[3]), math.hypot(q[2], q[3])
                diff = math.hypot(c[2] - q[2], c[3] - q[3])
                if min(n1, n2) > 0.015 and diff > 0.8 * max(n1, n2):   # its motion changed with the key
                    v = diff * min(c[4], q[4])
                    if v > best_v:
                        best, best_v = (c, q), v
        if best is not None:
            c, q = best
            self.obs.setdefault(key, []).append((c[2], c[3]))
            self.obs.setdefault(last[0], []).append((q[2], q[3]))
            self.pos = (c[0], c[1])
        self._decide()

    def _decide(self):
        means = {}
        for k, v in self.obs.items():
            v = v[-8:]
            if len(v) < self.MIN_EVENTS:
                continue
            mx, my = sum(d[0] for d in v) / len(v), sum(d[1] for d in v) / len(v)
            noise = sum(math.hypot(d[0] - mx, d[1] - my) for d in v) / len(v)
            if math.hypot(mx, my) > 0.015 and noise < 0.6 * math.hypot(mx, my):
                means[k] = (mx, my)
        if len(means) >= 2:
            self.player, self.key_vec = "motion", means

    def locate(self, img, blobs):
        return self.pos

    # -- steering
    def choose(self, img, blobs):
        """(key, hold_ms) toward the goals, ('', 0) to stay put, or None when steering has nothing to say."""
        p = self.locate(img, blobs)
        if p is None or not self.key_vec:
            return None
        m = self.masks(img)
        h, w = m["attract"].shape
        vx = vy = 0.0
        ry, rx = np.nonzero(m["repel"])
        if len(rx):
            dx, dy = (p[0] - (rx + 0.5) / w), (p[1] - (ry + 0.5) / h)
            d2 = dx * dx + dy * dy
            near = (d2 < 0.2 ** 2) & (d2 > 0.03 ** 2)
            if near.any():
                wgt = 1.0 / (d2[near] + 0.002)
                vx += float((dx[near] * wgt).sum()) / len(rx) * 0.02
                vy += float((dy[near] * wgt).sum()) / len(rx) * 0.02
        ay, ax = np.nonzero(m["attract"])
        on_goal = False
        if len(ax):
            dx, dy = ((ax + 0.5) / w - p[0]), ((ay + 0.5) / h - p[1])
            d = np.hypot(dx, dy)
            keep = d > 0.035           # the player's own pixels are not a goal
            dx, dy, d = dx[keep], dy[keep], d[keep]
        if len(ax) and len(d):
            i = int(d.argmin())
            on_goal = d[i] < 0.06
            if not on_goal:
                vx += float(dx[i]) / (float(d[i]) + 1e-6) * 0.5
                vy += float(dy[i]) / (float(d[i]) + 1e-6) * 0.5
        if math.hypot(vx, vy) < 0.15:
            return ("", 0) if (on_goal or len(rx)) else None
        best, best_c = None, 0.3
        for k, (kx, ky) in self.key_vec.items():
            n = math.hypot(kx, ky)
            if n < 0.005:
                continue
            c = (kx * vx + ky * vy) / (n * math.hypot(vx, vy))
            if c > best_c:
                best, best_c = k, c
        return (best, 200) if best else None


# ----------------------------------------------------------------------------- planner client
class Planner(threading.Thread):
    """Background thread: asks a local VLM server for a plan, never blocks step()."""

    def __init__(self, url: str):
        super().__init__(daemon=True)
        self.url = url.rstrip("/")
        self.lock = threading.Lock()
        self.request = None          # (seq, payload) the newest context to plan from
        self.result = None           # (seq, plan dict, latency)
        self.wake = threading.Event()
        self.ok = None
        self.start()

    def submit(self, seq: int, payload: dict):
        with self.lock:
            self.request = (seq, payload)
        self.wake.set()

    def take(self):
        with self.lock:
            r, self.result = self.result, None
        return r

    def run(self):
        while True:
            self.wake.wait()
            self.wake.clear()
            with self.lock:
                req, self.request = self.request, None
            if not req:
                continue
            seq, payload = req
            t = time.time()
            try:
                data = json.dumps(payload).encode()
                r = urllib.request.urlopen(urllib.request.Request(self.url + "/plan", data=data,
                                                                  headers={"Content-Type": "application/json"}),
                                           timeout=20)
                plan = json.loads(r.read().decode())
                self.ok = True
            except Exception as e:  # server down or slow: the fast layer carries on
                plan = {"error": repr(e)[:200]}
                self.ok = False
                time.sleep(1.0)
            with self.lock:
                self.result = (seq, plan, time.time() - t)


# ----------------------------------------------------------------------------- the agent
class Agent:
    def __init__(self):
        self.rng = random.Random(int(os.environ.get("GGA_AGENT_SEED", "0")))
        url = os.environ.get("GGA_VLM_URL", "")
        self.planner = Planner(url) if url else None
        self.games = 0
        self.last_tool = "skip"
        self._new_game(None)

    # -- per-game state
    def _new_game(self, obs):
        self.games += 1
        self.t_game = 0.0
        self.last_elapsed = obs.elapsed_s if obs is not None else -1.0
        self.ctrl = None
        self.frames = Frames()
        self.opener_queue: deque = deque()
        self.opener_runs = 0
        self.busy_until = 0.0            # game time until which the running program should finish
        self.frozen_since = None
        self.changes = deque(maxlen=50)  # recent per-step screen change
        self.macro_stats: dict = {}      # macro name -> [tries, total change, decision steps it ran]
        self.cur_macro = None
        self.cur_macro_start_change = 0.0
        self.idle_change = None          # EMA of screen change while nothing new was sent (the game's own motion)
        self.plan_seq = 0
        self.plan_sent_at = -9.0
        self.inflight = False
        self.sent_at: dict = {}
        self.notes: deque = deque(maxlen=6)
        self.vlm_plans = 0
        self.scores: deque = deque(maxlen=8)   # scores the planner read off the screen
        self.mode = "fast"                     # who drives: "plan" (the model) or "fast" (macros); see _arbitrate
        self.block_start = 0.0
        self.block_gain = 0.0                  # score gained in this block, from the model's readings
        self.last_read = None
        self.mode_rate = {"plan": [], "fast": [], "calm": []}   # score gained per second, per finished block
        self.blocks = 0
        self.recent_macros: deque = deque(maxlen=64)   # (game time, macro name): credit for score the model reads
        self.pace_votes: deque = deque(maxlen=5)   # the model's view: does this game need reflexes or thought?
        self.last_do = None
        self.held_keys = False
        self.steer = None                      # Steer: player found by key probes, steered by colour goals
        self.blobs_now = []
        self.blobs_prev = []

    # -- macro actions built from the parsed controls
    def _macros(self, w, h):
        c, m = self.ctrl, self.ctrl["mouse"]
        out = []
        for k in c["keys"]:
            if k in ("Shift",):
                continue
            out.append(("tap " + k, lambda k=k: Action("press_key", {"key": k, "hold_ms": 100})))
            if k in ARROWS or k in WASD or k == "Space":
                out.append(("hold " + k, lambda k=k: self._hold([k], self.rng.choice([400, 800, 1500]))))
                out.append(("long " + k, lambda k=k: self._hold([k], self.rng.choice([2500, 4000]))))
        arrows = [k for k in c["keys"] if k in ARROWS] or [k for k in c["keys"] if k in WASD]
        if len(arrows) >= 4:
            for a in arrows[:2]:
                for b in arrows[2:4]:
                    out.append((f"hold {a}+{b}", lambda a=a, b=b: self._hold([a, b], 600)))
        if "Shift" in c["keys"]:
            letters = [k for k in c["keys"] if len(k) == 1]
            for k in letters[:4]:
                out.append(("shift " + k, lambda k=k: self._hold(["Shift", k], 150)))
            for a in arrows[:4]:   # Shift + movement: sprint, dash, strafe
                out.append(("shift+" + a, lambda a=a: self._hold(["Shift", a], self.rng.choice([600, 1500]))))
        if c["digits"]:
            out.append(("type number", lambda: self._type(str(self.rng.randint(0, 60)) + "\n")))
        if c["typing"] and not c["digits"]:
            out.append(("type word", lambda: self._type(self.rng.choice(["cat", "tree", "game", "blue", "stone", "light"]))))
        if m["click"] or m["right"] or m["hold"] or m["drag"]:
            out.append(("click random", lambda: Action("click", {"x": self.rng.randrange(w), "y": self.rng.randrange(h)})))
            out.append(("click spot", lambda: self._click_spot(w, h)))
            out.append(("double click spot", lambda: self._double_click_spot(w, h)))
        if m["right"]:
            out.append(("right click", lambda: Action("click", {"x": self.rng.randrange(w), "y": self.rng.randrange(h), "button": "right"})))
        if m["drag"]:
            out.append(("drag", lambda: self._drag(w, h)))
        if m["hold"]:
            out.append(("hold mouse", lambda: self._hold_mouse(w, h)))
        if c.get("fire"):
            out.append(("aim fire", lambda: self._aim_fire(w, h)))
        if m["move"]:
            out.append(("move", lambda: Action("move", {"x": self.rng.randrange(w), "y": self.rng.randrange(h)})))
            out.append(("sweep", lambda: self._sweep(w, h)))
        if m["scroll"]:
            out.append(("scroll down", lambda: Action("scroll", {"x": w // 2, "y": h // 2, "dy": self.rng.choice([300, 600, 900])})))
            out.append(("scroll up", lambda: Action("scroll", {"x": w // 2, "y": h // 2, "dy": -600})))
        out.append(("wait", lambda: Action("wait", {"duration_ms": 400, "release_inputs": True})))
        return out

    def _moving_targets(self):
        """Objects that moved since the previous decision (enemies, projectiles), most object-like first."""
        prev = self.blobs_prev or []
        return [b for b in self.blobs_now
                if b[2] < 0.03 and not any(abs(b[0] - q[0]) < 0.008 and abs(b[1] - q[1]) < 0.008 for q in prev)]

    def _aim_fire(self, w, h):
        """Hold the fire button on a target for half a second, flying with a movement key half the time."""
        targets = self._moving_targets() or [b for b in self.blobs_now if b[2] < 0.03]
        if targets:
            b = targets[min(len(targets) - 1, int(self.rng.random() ** 2 * len(targets)))]
            x, y = b[0], b[1]
        else:
            x, y = self.rng.random(), self.rng.random()
        moves = [k for k in self.ctrl["keys"] if k in ARROWS + WASD]
        keys = [self.rng.choice(moves)] if moves and self.rng.random() < 0.5 else []
        steps = []
        for _ in range(2):
            jx, jy = x + self.rng.uniform(-0.02, 0.02), y + self.rng.uniform(-0.02, 0.02)
            steps.append({"keys": keys, "buttons": ["left"], "x": min(w - 1, max(0, int(jx * w))),
                          "y": min(h - 1, max(0, int(jy * h))), "duration_ms": 250})
        self.busy_until = self.t_game + 0.5
        return Action("sequence", {"steps": steps})

    def _hold(self, keys, ms):
        self.busy_until = self.t_game + ms / 1000
        return Action("sequence", {"steps": [{"keys": keys, "duration_ms": ms}, {"keys": [], "duration_ms": 0}]})

    def _hold_mouse(self, w, h):
        """A held click (charge, aim): wait for it to finish, since any new reply releases the button."""
        ms = self.rng.choice([400, 900, 1500, 2000])
        if self.rng.random() < 0.5:
            x, y = w // 2, h // 2
        else:
            spots = self.frames.bright_spots(6)
            x, y = self.rng.choice(spots) if spots else (0.5, 0.5)
            x, y = min(w - 1, int(x * w)), min(h - 1, int(y * h))
        self.busy_until = self.t_game + ms / 1000 + 0.15
        return Action("drag", {"x": x, "y": y, "x2": x, "y2": y, "hold_ms": ms})

    def _type(self, text):
        steps = []
        for ch in text:
            k = "Enter" if ch == "\n" else ch
            steps += [{"keys": [k], "duration_ms": 60}, {"keys": [], "duration_ms": 60}]
        self.busy_until = self.t_game + 0.12 * len(text)
        return Action("sequence", {"steps": steps[:200]})

    def _click_spot(self, w, h):
        spots = self.frames.bright_spots(6)
        if not spots:
            return Action("click", {"x": w // 2, "y": h // 2})
        # favour the most object-like spot, but keep trying the others
        x, y = spots[min(len(spots) - 1, int(self.rng.random() ** 2 * len(spots)))]
        return Action("click", {"x": min(w - 1, int(x * w)), "y": min(h - 1, int(y * h))})

    def _double_click_spot(self, w, h):
        spots = self.frames.bright_spots(6)
        x, y = self.rng.choice(spots) if spots else (0.5, 0.5)
        x, y = min(w - 1, int(x * w)), min(h - 1, int(y * h))
        self.busy_until = self.t_game + 0.3
        down = {"x": x, "y": y, "buttons": ["left"], "duration_frames": 1}
        up = {"x": x, "y": y, "duration_frames": 1}
        return Action("sequence", {"steps": [up, down, up, down, up]})

    def _drag(self, w, h):
        spots = self.frames.bright_spots(6) if self.rng.random() < 0.5 else []
        if spots:   # grab an object (a block, a piece, a stone) rather than empty space
            x, y = self.rng.choice(spots)
            x, y = min(w - 1, int(x * w)), min(h - 1, int(y * h))
        else:
            x, y = self.rng.randrange(w), self.rng.randrange(int(h * 0.7))
        x2, y2 = self.rng.randrange(w), self.rng.randrange(h)
        self.busy_until = self.t_game + 1.5
        return Action("drag", {"x": x, "y": y, "x2": x2, "y2": y2, "hold_ms": 100})

    def _sweep(self, w, h):
        y = self.rng.randrange(h)
        steps = [{"x": int(w * i / 10), "y": y, "duration_ms": 80} for i in range(1, 10)]
        self.busy_until = self.t_game + 0.8
        return Action("sequence", {"steps": steps})

    def _opener(self, w, h):
        q = deque()
        c = self.ctrl
        q.append(Action("press_key", {"key": "Enter"}))
        q.append(Action("click", {"x": w // 2, "y": int(h * 0.62)}))
        q.append(Action("press_key", {"key": "Space"}))
        q.append(Action("click", {"x": w // 2, "y": h // 2}))
        for x, y in self.frames.bright_spots(3):
            q.append(Action("click", {"x": min(w - 1, int(x * w)), "y": min(h - 1, int(y * h))}))
        for k in c["keys"][:2]:
            q.append(Action("press_key", {"key": k}))
        if self.opener_runs % 2 == 1:
            q.append(Action("press_key", {"key": "r"}))
            q.append(Action("press_key", {"key": "Escape"}))
        if self.opener_runs % 3 == 2:   # the game may sit below the fold, or behind a page that scrolls
            q.append(Action("scroll", {"x": w // 2, "y": h // 2, "dy": 1500}))
            q.append(Action("click", {"x": w // 2, "y": h // 2}))
        self.opener_runs += 1
        return q

    SCORE_CREDIT = 6.0   # in screen-change units, shared by the macros of the last CREDIT_WINDOW_S before a reading
    CREDIT_WINDOW_S = 3.0

    def _credit_score(self, shot_t, up):
        """The model read a higher (lower) score on the screenshot taken at shot_t: credit (blame) the macros
        sent in the seconds before it. Screen change alone rewards chaos; this ties the explorer to score.
        A drop is often a restart, so it costs a third as much."""
        names = [n for t, n in self.recent_macros if shot_t - self.CREDIT_WINDOW_S <= t <= shot_t]
        if not names:
            return
        d = (self.SCORE_CREDIT if up else -self.SCORE_CREDIT / 3) / len(names)
        for n in names:
            self.macro_stats.setdefault(n, [0, 0.0, 0])[1] += d

    def _pick_macro(self, macros):
        # optimistic bandit on screen change per try
        best, best_v = None, -math.inf   # every move can score below 0 (less change than the game's own motion)
        for name, fn in macros:
            n, tot, steps = self.macro_stats.get(name, [0, 0.0, 0])
            v = (tot / steps if steps else 5.0) + 2.0 * (1.0 / (1 + n)) + self.rng.random() * 0.5
            if v > best_v:
                best, best_v = (name, fn), v
        return best

    # -- VLM plan handling
    def _plan_to_action(self, plan, w, h):
        ops = plan.get("do") if isinstance(plan, dict) else None
        if not ops:
            return None
        steps, dur = [], 0
        for op in ops[:12]:
            try:
                kind = op[0]
                if kind == "click":
                    x, y = self._snap(op[1] / 999.0, op[2] / 999.0, w, h)
                    btn = op[3] if len(op) > 3 and op[3] in ("left", "right") else "left"
                    steps += [{"x": x, "y": y, "duration_frames": 1}, {"x": x, "y": y, "buttons": [btn], "duration_frames": 2},
                              {"keys": [], "duration_frames": 1}]
                    dur += 4
                elif kind == "dblclick":
                    x, y = self._snap(op[1] / 999.0, op[2] / 999.0, w, h)
                    up, down = {"x": x, "y": y, "duration_frames": 1}, {"x": x, "y": y, "buttons": ["left"], "duration_frames": 1}
                    steps += [up, down, up, down, up]
                    dur += 5
                elif kind == "move":
                    steps.append({"x": int(op[1] * (w - 1) / 999), "y": int(op[2] * (h - 1) / 999), "duration_frames": 2})
                    dur += 2
                elif kind in ("key", "hold"):
                    keys = [k for k in str(op[1]).split("+") if k][:8]
                    ms = int(op[2]) if len(op) > 2 else (100 if kind == "key" else 600)
                    ms = max(50, min(3000, ms))
                    steps += [{"keys": keys, "duration_ms": ms}, {"keys": [], "duration_frames": 1}]
                    dur += ms * FPS // 1000 + 1
                elif kind == "drag":
                    x, y = int(op[1] * (w - 1) / 999), int(op[2] * (h - 1) / 999)
                    x2, y2 = int(op[3] * (w - 1) / 999), int(op[4] * (h - 1) / 999)
                    steps.append({"x": x, "y": y, "duration_frames": 1})
                    for i in range(1, 7):
                        steps.append({"x": x + (x2 - x) * i // 6, "y": y + (y2 - y) * i // 6, "buttons": ["left"], "duration_frames": 2})
                    steps.append({"x": x2, "y": y2, "duration_frames": 1})
                    dur += 15
                elif kind == "type":
                    for ch in str(op[1])[:20]:
                        steps += [{"keys": ["Enter" if ch == "\n" else ch], "duration_ms": 60}, {"keys": [], "duration_ms": 50}]
                        dur += 3
                elif kind == "wait":
                    ms = max(50, min(3000, int(op[1])))
                    steps.append({"keys": [], "duration_ms": ms})
                    dur += ms * FPS // 1000
                elif kind == "scroll":
                    pass  # scroll is not a sequence step; handled as a single action below
            except Exception:
                continue
        if not steps:
            sc = next((op for op in ops if op and op[0] == "scroll"), None)
            if sc:
                return Action("scroll", {"x": w // 2, "y": h // 2, "dy": int(max(-3000, min(3000, sc[1])))})
            return None
        self.busy_until = self.t_game + dur / FPS
        return Action("sequence", {"steps": steps[:200]})

    BLOCK_S = 15.0
    STATIC_CHANGE = 0.5   # mean screen change per decision with no input below this: the game waits for the player

    def _arbitrate(self):
        """Who drives this game. The fast layer starts. A real-time game (the screen moves by itself) stays
        with it, unless its brief asks for typed text: the model is too slow to drive one, and a trial costs lives. A game that waits for the player
        gets blocks of BLOCK_S seconds for each driver, then the one whose score (read off the screen by the
        model) rises faster drives, with one block of the other every 4th; a tie goes to the fast layer.
        A real-time game compares the fast layer's busy play with calm play (it mostly holds still) the same
        way: in many such games constant random input is what loses lives."""
        if self.planner is None or not self.planner.ok:
            self.mode = os.environ.get("GGA_FORCE_MODE", "fast")   # testing only: force a style without a model
            return
        if self.t_game - self.block_start < self.BLOCK_S:
            return
        self.mode_rate[self.mode].append(self.block_gain / max(1e-6, self.t_game - self.block_start))
        self.blocks += 1
        self.block_start, self.block_gain = self.t_game, 0.0
        static = self.idle_change is not None and self.idle_change < self.STATIC_CHANGE
        static = static or bool(self.ctrl and self.ctrl.get("text"))   # typed answers need the model's reading
        if self.ctrl and self.ctrl.get("lower"):
            static = False   # lower wins: the score-rate comparison would reward a ticking clock
        r = {m: (sum(v[-3:]) / len(v[-3:]) if v else None) for m, v in self.mode_rate.items()}
        if self.ctrl and self.ctrl.get("lower"):
            new = "fast"
        elif not static:
            # a real-time game: busy play against calm play (mostly hold still), by the score rate
            if r["calm"] is None:
                new = "calm"
            elif self.blocks % 4 == 0:
                new = "fast" if self.mode == "calm" else "calm"
            else:
                new = "calm" if r["calm"] > (r["fast"] or 0) else "fast"
        elif r["plan"] is None:
            new = "plan"
        elif self.blocks % 4 == 0:
            new = "fast" if self.mode == "plan" else "plan"   # re-check the other one
        else:
            new = "plan" if r["plan"] > r["fast"] else "fast"
        if new != self.mode:
            self.notes.append(f"mode now {new}")
        self.mode = new

    def _snap(self, fx, fy, w, h, radius=0.06):
        """Model clicks are often a little off: move one onto the centre of the nearest detected object
        (button, target) when one is that close, else keep it."""
        best, bd = None, radius
        for b in self.frames.blobs():
            d = ((b[0] - fx) ** 2 + ((b[1] - fy) * h / max(w, 1)) ** 2) ** 0.5
            if d < bd and b[2] < 0.08:
                best, bd = b, d
        if best is not None:
            fx, fy = best[0], best[1]
        return min(w - 1, max(0, int(fx * (w - 1)))), min(h - 1, max(0, int(fy * (h - 1))))

    def _payload(self, obs):
        info = obs.info or {}
        return {"image": __import__("base64").b64encode(obs.image).decode(), "brief": info.get("description", ""),
                "controls": info.get("controls", ""), "notes": list(self.notes), "t": round(obs.elapsed_s, 1),
                "width": info.get("width"), "height": info.get("height"),
                "frozen_s": round(self.t_game - self.frozen_since, 1) if self.frozen_since is not None else 0,
                "last_do": self.last_do, "score_trend": list(self.scores)[-5:]}

    # -- main entry
    def step(self, obs, tools):
        try:
            a = self._step(obs)
        except Exception as e:  # never raise
            a = Action("skip", {}, {"error": repr(e)[:200]})
        self.last_tool = a.tool
        return a

    def _step(self, obs):
        if obs.elapsed_s < self.last_elapsed - 0.5 or (obs.elapsed_s == self.last_elapsed and not obs.last_action):
            self._new_game(obs)
        dropped = (obs.last_action or {}).get("dropped") or []
        if any(d.get("code") in ("reload", "relaunch") for d in dropped):
            self.opener_queue = deque()
            self.busy_until = 0
        self.last_elapsed = obs.elapsed_s
        self.t_game = obs.elapsed_s
        info = obs.info or {}
        w, h = int(info.get("width", 1600)), int(info.get("height", 1000))
        if self.ctrl is None:
            self.ctrl = parse_controls(info.get("controls", "") + " " + info.get("description", ""))
            if np is not None and STEER:
                self.steer = Steer(parse_goals(info.get("description", "") + ". " + info.get("controls", "")))
            self.macros = self._macros(w, h)
            self.opener_queue = self._opener(w, h)

        change = self.frames.update(obs.image)
        self.changes.append(change)
        combat = bool(self.ctrl and self.ctrl.get("fire"))
        if combat or (self.steer is not None and self.steer.goals["attract"] + self.steer.goals["repel"]):
            self.blobs_prev, self.blobs_now = self.blobs_now, self.frames.blobs()
            if self.steer is not None and self.steer.probe is not None and self.t_game >= self.busy_until:
                self.steer.end_probe(self.frames.last)
        if change < 0.3:
            self.frozen_since = self.frozen_since if self.frozen_since is not None else self.t_game
        else:
            self.frozen_since = None
        frozen = self.t_game - self.frozen_since if self.frozen_since is not None else 0.0

        # credit the macro that was running for the change it produced
        base = self.idle_change if self.idle_change is not None else 0.0
        if self.cur_macro is not None:
            st = self.macro_stats.setdefault(self.cur_macro, [0, 0.0, 0])
            st[1] += max(-2.0, min(change, 20.0) - base)   # only change beyond what the game does by itself
            st[2] += 1   # per step, so long programs (holds, sequences) are not favoured just for lasting longer
        if self.last_tool in ("skip", "wait") and self.t_game >= self.busy_until:
            self.idle_change = change if self.idle_change is None else 0.8 * self.idle_change + 0.2 * change

        # 1. VLM plan, if one arrived
        if self.planner is not None:
            got = self.planner.take()
            if got is not None:
                self.inflight = False
            got_seq_ok = got is not None and got[0] == self.plan_seq
            if self.t_game - self.plan_sent_at > 0.4 and (not self.inflight or self.t_game - self.plan_sent_at > PLAN_TIMEOUT_S):
                self.inflight = True
                self.plan_seq += 1
                self.plan_sent_at = self.t_game
                self.sent_at = {k: v for k, v in self.sent_at.items() if k >= self.plan_seq - 2}
                self.sent_at[self.plan_seq] = self.t_game
                self.planner.submit(self.plan_seq, self._payload(obs))
            # accept the newest answer unless its screenshot is too old (a slow model is still worth it)
            if got and got_seq_ok and "do" in got[1] and self.t_game - self.sent_at.get(got[0], -1e9) < PLAN_MAX_AGE_S:
                if got[1].get("note"):
                    self.notes.append(str(got[1]["note"])[:120])
                if isinstance(got[1].get("score"), (int, float)):
                    sc = float(got[1]["score"])
                    self.scores.append(sc)
                    if self.last_read is not None and sc > self.last_read:
                        self.block_gain += min(sc - self.last_read, 1e6)   # a drop is a restart: no credit, no blame
                    if self.last_read is not None and sc != self.last_read:
                        self._credit_score(self.sent_at.get(got[0], self.t_game), sc > self.last_read)
                    self.last_read = sc
                self.last_do = got[1].get("do")
                pace = got[1].get("pace")
                if pace in ("fast", "slow"):
                    self.pace_votes.append(pace)
                # in fast mode a plan only unsticks a frozen screen, once the opener has had its turn: menu plans
                # mid-game sent working fast play elsewhere (run 7)
                use = self.mode == "plan" or (frozen > 2.0 and not self.opener_queue)
                act = self._plan_to_action(got[1], w, h) if use else None
                if act is not None:
                    self.vlm_plans += 1
                    self.cur_macro = None
                    self.opener_queue.clear()
                    return Action(act.tool, act.params, {"src": "vlm", "lat": round(got[2], 2), "rs": self.last_read,
                                                         "mode": self.mode})

        self._arbitrate()

        # 2. opener (start screens, game over, frozen screens); the model handles screens while it drives.
        # Checked before a running program: a long hold on a screen that no longer changes (game over) only
        # wastes time, so a frozen screen cuts it short.
        driving = self.planner is not None and self.planner.ok and self.mode == "plan"
        if frozen > (8.0 if driving else 2.5) and not self.opener_queue and self.rng.random() < 0.5:
            self.opener_queue = self._opener(w, h)
            self.frozen_since = self.t_game
            self.busy_until = 0.0
        if self.opener_queue:
            self.cur_macro = None
            return Action(*_unpack(self.opener_queue.popleft()), {"src": "opener"})

        # 3. let a running program finish
        if self.t_game < self.busy_until:
            return Action("skip", {})

        # 4. explore/exploit macro actions from the brief's controls
        if driving and self.vlm_plans:
            return Action("skip", {})   # the planner is driving: leave room for its plans
        if self.steer is not None and self.steer.active() and self.rng.random() < 0.85:
            c = self.steer.choose(self.frames.last_rgb, self.blobs_now)
            if c is not None:
                self.cur_macro = None
                if not c[0]:
                    return Action("skip", {}, {"src": "steer", "mode": self.mode, "pl": str(self.steer.player),
                                               "pos": self.steer.pos})
                self.steer.start_probe(c[0], self.frames.last)
                act = self._hold([c[0]], c[1])
                return Action(act.tool, act.params, {"src": "steer", "k": c[0], "mode": self.mode,
                                                     "pl": str(self.steer.player), "pos": self.steer.pos})
        if self.mode == "calm" and self.rng.random() < 0.8:
            self.cur_macro = None
            return Action("skip", {}, {"src": "calm", "mode": self.mode})
        if self.ctrl.get("fire") and frozen < 1.0 and self.rng.random() < 0.7:
            # an aim-and-fire game: keep shooting at what moves, fly meanwhile
            self.cur_macro = "aim fire"
            self.macro_stats.setdefault("aim fire", [0, 0.0, 0])[0] += 1
            act = self._aim_fire(w, h)
            return Action(act.tool, act.params, {"src": "fire", "mode": self.mode})
        dirs = [k for k in self.ctrl["keys"] if k in ARROWS + WASD]
        if (self.steer is not None and self.steer.player is None and dirs and self.blobs_now
                and self.steer.goals["attract"] + self.steer.goals["repel"]
                and self.steer.probes < 60 and frozen < 1.0 and self.rng.random() < 0.6):
            # learn the controls: which object moves, and how, for each direction key
            k = dirs[self.steer.probes % len(dirs)]
            self.steer.probes += 1
            self.steer.start_probe(k, self.frames.last)
            self.cur_macro = None
            act = self._hold([k], 300)
            return Action(act.tool, act.params, {"src": "probe", "k": k, "mode": self.mode})
        if self.rng.random() < 0.25:   # keep some uniform exploration: screen change is not score
            name, fn = self.rng.choice(self.macros)
        else:
            name, fn = self._pick_macro(self.macros)
        parts = name.split(" ")
        if (self.steer is not None and len(parts) == 2 and parts[0] in ("tap", "hold", "long")
                and parts[1] in ARROWS + WASD and self.blobs_now):
            self.steer.start_probe(parts[1], self.frames.last)
        self.macro_stats.setdefault(name, [0, 0.0, 0])[0] += 1
        self.cur_macro = name
        self.recent_macros.append((self.t_game, name))
        act = fn()
        return Action(act.tool, act.params, {"src": "macro", "m": name, "rs": self.last_read, "mode": self.mode,
                                             "ic": None if self.idle_change is None else round(self.idle_change, 2)})


def _unpack(a):
    return a.tool, a.params
