"""Phase 0 baseline: uniform random inputs from the universal action space (seed 0)."""
import random

from gga.protocol import Action

KEYS = ["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown", "Space", "Enter", "w", "a", "s", "d"]


class Agent:
    def __init__(self):
        self.rng = random.Random(0)

    def step(self, obs, tools):
        r = self.rng
        w, h = obs.info["width"], obs.info["height"]
        p = r.random()
        if p < 0.25:
            return Action("skip", {})
        if p < 0.50:
            return Action("click", {"x": r.randrange(w), "y": r.randrange(h)})
        if p < 0.65:
            return Action("move", {"x": r.randrange(w), "y": r.randrange(h)})
        if p < 0.85:
            return Action("press_key", {"key": r.choice(KEYS), "hold_ms": r.choice([100, 300, 600])})
        return Action("sequence", {"steps": [{"keys": [r.choice(KEYS)], "duration_ms": r.choice([500, 1000])},
                                             {"keys": [], "duration_ms": 0}]})
