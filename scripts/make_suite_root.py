"""Build suite_root/: the dataset harness plus our practice games and their score readers.

    python scripts/make_suite_root.py
    cd suite_root && python -m gga.runner --games suite_train --agent ../agents/random_agent.py --minutes 1

The dataset in data/ is never modified. gga/ is copied (the harness finds its root from its own location);
the kit, evaluation code and sample games are symlinked.
"""
import json
import os
import shutil
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("GGA_DATA", REPO / "data"))          # the competition dataset
SUITE = REPO / "suite"
ROOT = Path(os.environ.get("GGA_SUITE_ROOT", REPO / "suite_root"))


def main():
    if ROOT.exists():
        shutil.rmtree(ROOT)
    ROOT.mkdir()
    shutil.copytree(DATA / "gga", ROOT / "gga", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy2(SUITE / "overlay" / "readers_init.py", ROOT / "gga" / "readers" / "__init__.py")
    shutil.copy2(SUITE / "overlay" / "readers_pause.py", ROOT / "gga" / "readers" / "pause.py")
    for name in ("kit", "kaggle_evaluation", "submission", "__init__.py"):
        (ROOT / name).symlink_to(DATA / name)
    (ROOT / "assets").mkdir()
    for d in (DATA / "assets").iterdir():
        (ROOT / "assets" / d.name).symlink_to(d)
    (ROOT / "assets" / "suite").symlink_to(SUITE / "assets" / "suite")
    games = json.loads((DATA / "games.json").read_text())
    suite = json.loads((SUITE / "games_suite.json").read_text())["games"]
    clash = set(games["games"]) & set(suite)
    assert not clash, clash
    games["games"].update(suite)
    (ROOT / "games.json").write_text(json.dumps(games, indent=1))
    print(f"suite root at {ROOT}: {len(games['games'])} games ({len(suite)} practice)")


if __name__ == "__main__":
    main()
