"""Phase 0 baseline: always reply skip. Measures the call cadence of step().

UNVERIFIED: written from the competition description before reading
gga/protocol.py. Check the import path and Action signature against it.
"""
import json
import os
import time

from gga.protocol import Action  # verify against data/gga/protocol.py

LOG = os.environ.get("GGA_STEP_LOG", "logs/stub_steps.jsonl")


class Agent:
    def __init__(self):
        os.makedirs(os.path.dirname(LOG) or ".", exist_ok=True)
        self._f = open(LOG, "a")
        self._t0 = time.monotonic()

    def step(self, obs, tools):
        t = time.monotonic()
        rec = {
            "wall_s": round(t - self._t0, 4),
            "elapsed_s": getattr(obs, "elapsed_s", None),
            "n_frames": len(getattr(obs, "frames", []) or []),
            "n_history": len(getattr(obs, "history", []) or []),
            "last_action": repr(getattr(obs, "last_action", None))[:200],
        }
        info = getattr(obs, "info", None)
        if info is not None:
            rec["remaining_s"] = getattr(info, "remaining_s", None)
            rec["size"] = [getattr(info, "width", None), getattr(info, "height", None)]
        self._f.write(json.dumps(rec) + "\n")
        self._f.flush()
        return Action(tool="skip", params={})
