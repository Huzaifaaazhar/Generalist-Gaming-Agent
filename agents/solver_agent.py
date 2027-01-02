"""The public scripted solvers (Tong Hui Kang, Apache 2.0) as a standalone agent for local scoring:
the 4 released games go to their solver, anything else to solvers.generic. Used to measure and
improve the solvers; the submission notebooks carry the same files.

SOLVER_LOG_DIR (optional): each process writes the Cavebots solver's log to <dir>/cavebots_<pid>.log,
from which its survival time is read (Cavebots has no score reader)."""
import os
import sys
from pathlib import Path

if os.environ.get("SOLVER_LOG_DIR"):
    Path(os.environ["SOLVER_LOG_DIR"]).mkdir(parents=True, exist_ok=True)
    os.environ["CAVEBOTS_LOG"] = str(Path(os.environ["SOLVER_LOG_DIR"]) / f"cavebots_{os.getpid()}.log")
sys.path.insert(0, str(Path(__file__).resolve().parent))
from solvers.dispatch import Agent  # noqa: E402,F401
