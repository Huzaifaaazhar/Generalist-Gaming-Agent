"""Build our Qwen3.8-Flash-Next notebook from ozertuu's public "GGA Agent 0.429+" (Apache 2.0),
with the four sample-game solvers and their router removed, so every game, sample or hidden,
is played by the same general agent (start step + Qwen actor + background coach).

Usage: python3 build.py SOURCE.ipynb  -> writes gga-qwen-general.ipynb next to this file."""
import json, sys
from pathlib import Path

src = json.load(open(sys.argv[1]))
cells = src["cells"]
assert len(cells) == 34, len(cells)

def text(i): return "".join(cells[i]["source"])
def md(s): return {"cell_type": "markdown", "metadata": {}, "source": s}
def code(s): return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": s}

header = md("""# GGA general agent: Qwen3.8-Flash-Next actor + coach, no game-specific code

Every game, including the four public practice games, is played by one general agent: a start step that clicks
through title screens, a fast Qwen3.8-Flash-Next actor that writes a short command line every reply, and a
background coach that keeps notes per game. Nothing reads a game's id, title or genre.

**Source.** This notebook is ozertuu's public notebook [GGA Agent 0.429+](https://www.kaggle.com/code/ozertuu/gga-agent-0-429)
(Apache 2.0), which credits its own sources (nihilisticneuralnet, Pratham Jain, kozykappa, lightningv08, dfranzen and others)
in the cells below. Our changes:
1. Removed the scripted solvers for the four practice games and the router that sent those games to them.
2. The prompt no longer includes the game's title or genre (only published for the practice games).
3. Added a short local check of one game in the commit run (skipped in the competition run).

**Model.** Qwen3.8-Flash-Next W4A16 (Qwen Community License 1.0) with its MTP drafter, served by SGLang (Pennyroyal v2.5.3).""")

out = [header]
for i, c in enumerate(cells):
    if i in (0, 1, 2) or 20 <= i <= 31:       # original headers, solvers, router
        continue
    c = dict(c, outputs=[], execution_count=None) if c["cell_type"] == "code" else dict(c)
    s = text(i)
    if i == 13:
        old = "for key in ('title', 'genre'):"
        assert old in s
        s = s.replace(old, "for key in ():   # title and genre are not used (practice games only)")
    if i == 33:
        smoke = '''
# Quick local check in the commit run only: one practice game for 1 minute through the same Agent class.
if not RERUN:
    from collections import Counter
    from gga.game import Game
    game = Game('off_line'); game.initialize({'minutes': 1.0})
    tools, agent, kinds = game.tools(), Agent(), Counter()
    while not game.is_terminal():
        obs = game.get_observation()
        action = agent.step(obs, tools)
        kinds[action.tool] += 1
        game.handle_tool(action.tool, action.params)
    game.stop()
    print('smoke actions', dict(kinds))
'''
        marker = "Path('/kaggle/working/agent.py')"
        assert marker in s
        s = s.replace(marker, smoke.strip() + "\n" + marker, 1)
    c["source"] = s
    out.append(c)

nb = dict(src, cells=out)
dst = Path(__file__).with_name("gga-qwen-general.ipynb")
dst.write_text(json.dumps(nb, indent=1))
print("wrote", dst, len(out), "cells")
