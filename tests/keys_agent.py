"""Test-only agent: Enter twice, then hold the keys in GGA_TEST_KEYS (comma list) forever."""
import os

from gga.protocol import Action


class Agent:
    def __init__(self):
        self.n = 0
        self.keys = os.environ.get("GGA_TEST_KEYS", "ArrowRight").split(",")

    def step(self, obs, tools):
        self.n += 1
        if self.n < 3:
            return Action("press_key", {"key": "Enter"})
        return Action("hold_keys", {"keys": self.keys, "duration_ms": 2000})
