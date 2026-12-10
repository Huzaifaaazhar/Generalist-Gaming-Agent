"""Test-only agent: Enter once, then hold ArrowRight forever (checks lap_timer scoring)."""
from gga.protocol import Action


class Agent:
    def __init__(self):
        self.n = 0

    def step(self, obs, tools):
        self.n += 1
        if self.n < 3:
            return Action("press_key", {"key": "Enter"})
        return Action("hold_keys", {"keys": ["ArrowRight"], "duration_ms": 2000})
