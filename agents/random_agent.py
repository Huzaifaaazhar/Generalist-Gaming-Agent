"""Phase 0 baseline: random inputs drawn from the controls in the brief.

UNVERIFIED: tool names and param keys come from the competition description;
fix them against gga/protocol.py before running.
"""
import random

from gga.protocol import Action  # verify against data/gga/protocol.py

FALLBACK_KEYS = ["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown", "Space", "Enter"]


class Agent:
    def __init__(self, seed: int = 0):
        self.rng = random.Random(seed)

    def step(self, obs, tools):
        try:
            info = obs.info
            w, h = int(info.width), int(info.height)
            r = self.rng.random()
            if r < 0.3:
                return Action(tool="skip", params={})
            if r < 0.6:
                return Action(tool="click", params={"x": self.rng.randrange(w), "y": self.rng.randrange(h)})
            return Action(tool="press_key", params={"key": self.rng.choice(FALLBACK_KEYS)})
        except Exception:
            return Action(tool="skip", params={})
