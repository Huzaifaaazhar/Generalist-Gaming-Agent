"""Phase 0 baseline: presses nothing (always skip). Defines each game's 0-point floor."""
from gga.protocol import Action


class Agent:
    def step(self, obs, tools):
        return Action("skip", {})
