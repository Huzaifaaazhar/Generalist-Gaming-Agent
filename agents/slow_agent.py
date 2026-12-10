"""Phase 0 probe: the sample agent's policy, but every step() sleeps GGA_PROBE_SLEEP_S (default 0.7 s).
Shows what latency costs: which grid point a late reply reaches and what history holds."""
import os
import time

from gga.protocol import Action

SLEEP = float(os.environ.get("GGA_PROBE_SLEEP_S", "0.7"))
OPENING = ("Space", "Enter")


class Agent:
    def __init__(self):
        self.turn = 0
        self.last = float("inf")

    def step(self, obs, tools):
        if obs.elapsed_s < self.last:
            self.turn = 0
        self.last = obs.elapsed_s
        self.turn += 1
        time.sleep(SLEEP)
        if self.turn <= len(OPENING):
            return Action("press_key", {"key": OPENING[self.turn - 1]}, {"n_history": len(obs.history)})
        return Action("sequence", {"steps": [{"keys": ["ArrowRight"], "duration_ms": 0}]},
                      {"n_history": len(obs.history)})
